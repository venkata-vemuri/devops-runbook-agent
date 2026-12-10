terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project   = var.name
      ManagedBy = "terraform"
    }
  }
}

variable "region" {
  type    = string
  default = "eu-north-1"
}

variable "name" {
  type    = string
  default = "runbook-agent"
}

variable "image_tag" {
  description = "Tag of the container image pushed to ECR"
  type        = string
  default     = "v1"
}

variable "alert_email" {
  description = "Email for the error alarm (AWS sends a confirmation link)"
  type        = string
  default     = ""
}

variable "llm_provider" {
  description = "Which model backend the Lambda uses: anthropic (API key in Secrets Manager) or bedrock"
  type        = string
  default     = "anthropic"
  validation {
    condition     = contains(["anthropic", "bedrock"], var.llm_provider)
    error_message = "llm_provider must be anthropic or bedrock."
  }
}

variable "bedrock_model_id" {
  description = "Bedrock model or inference-profile id (copy it from the Bedrock console). Only used when llm_provider = bedrock"
  type        = string
  default     = ""
}

variable "bedrock_resource_arns" {
  description = "ARNs the Lambda may invoke: the model and, if you use an inference profile, the profile and its underlying models. Keep this list as small as possible"
  type        = list(string)
  default     = []
}

# --- Container registry -----------------------------------------------------

resource "aws_ecr_repository" "app" {
  name                 = var.name
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true # lets `terraform destroy` remove the repo even with images in it

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 3 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 3 }
      action       = { type = "expire" }
    }]
  })
}

# --- Secret (container only; the value is set by hand, never in Terraform) --

resource "aws_secretsmanager_secret" "app" {
  name                    = "${var.name}/credentials"
  description             = "JSON with anthropic_api_key and access_token"
  recovery_window_in_days = 0 # delete immediately on destroy so the name can be reused
}

# --- Logs and IAM (least privilege) -----------------------------------------

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.name}"
  retention_in_days = 14
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  name               = "${var.name}-lambda"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

data "aws_iam_policy_document" "lambda" {
  statement {
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.lambda.arn}:*"]
  }
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.app.arn]
  }
  # Added only when the Bedrock backend is selected; Converse needs InvokeModel permission.
  dynamic "statement" {
    for_each = var.llm_provider == "bedrock" ? [1] : []
    content {
      actions   = ["bedrock:InvokeModel"]
      resources = var.bedrock_resource_arns
    }
  }
}

resource "aws_iam_role_policy" "lambda" {
  name   = "least-privilege"
  role   = aws_iam_role.lambda.id
  policy = data.aws_iam_policy_document.lambda.json
}

# --- Lambda (container image) -----------------------------------------------

resource "aws_lambda_function" "app" {
  function_name = var.name
  role          = aws_iam_role.lambda.arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.app.repository_url}:${var.image_tag}"
  memory_size   = 512
  timeout       = 30

  environment {
    variables = {
      SECRET_ARN       = aws_secretsmanager_secret.app.arn
      LLM_PROVIDER     = var.llm_provider
      BEDROCK_MODEL_ID = var.bedrock_model_id
    }
  }

  depends_on = [aws_cloudwatch_log_group.lambda, aws_iam_role_policy.lambda]
}

# --- API Gateway (HTTP API) with throttling ---------------------------------

resource "aws_apigatewayv2_api" "app" {
  name          = var.name
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "app" {
  api_id                 = aws_apigatewayv2_api.app.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.app.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "ask" {
  api_id    = aws_apigatewayv2_api.app.id
  route_key = "POST /ask"
  target    = "integrations/${aws_apigatewayv2_integration.app.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.app.id
  name        = "$default"
  auto_deploy = true

  # Caps spend if the URL leaks: at most 1 request/second sustained, bursts of 3.
  default_route_settings {
    throttling_rate_limit  = 1
    throttling_burst_limit = 3
  }
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.app.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.app.execution_arn}/*/*"
}

# --- Alarm ------------------------------------------------------------------

resource "aws_sns_topic" "alerts" {
  name = "${var.name}-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  count     = var.alert_email == "" ? 0 : 1
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

resource "aws_cloudwatch_metric_alarm" "errors" {
  alarm_name          = "${var.name}-errors"
  alarm_description   = "Lambda reported at least one error in 5 minutes"
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = aws_lambda_function.app.function_name }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# --- Outputs ----------------------------------------------------------------

output "api_url" {
  value = "${aws_apigatewayv2_api.app.api_endpoint}/ask"
}

output "ecr_repository_url" {
  value = aws_ecr_repository.app.repository_url
}

output "secret_name" {
  value = aws_secretsmanager_secret.app.name
}
