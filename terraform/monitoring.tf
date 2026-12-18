# --- Monitoring: metrics come from the one log line per request written by runbook_agent/metrics.py ---

variable "hourly_input_token_limit" {
  description = "Alarm if the agent reads more than this many input tokens in one hour (a cost guard)"
  type        = number
  default     = 200000
}

locals {
  metric_namespace = "RunbookAgent"
  metric_dimension = { Service = "runbook-agent" }
}

resource "aws_cloudwatch_metric_alarm" "latency_p95" {
  alarm_name          = "${var.name}-latency-p95"
  alarm_description   = "95th percentile request time above 20 seconds for 10 minutes"
  namespace           = local.metric_namespace
  metric_name         = "LatencyMs"
  dimensions          = local.metric_dimension
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 2
  threshold           = 20000
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "unauthorized" {
  alarm_name          = "${var.name}-unauthorized"
  alarm_description   = "10 or more requests with a wrong or missing token in 5 minutes (someone guessing?)"
  namespace           = local.metric_namespace
  metric_name         = "Unauthorized"
  dimensions          = local.metric_dimension
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 10
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "token_spend" {
  alarm_name          = "${var.name}-token-spend"
  alarm_description   = "Input tokens in one hour above the limit (cost guard)"
  namespace           = local.metric_namespace
  metric_name         = "InputTokens"
  dimensions          = local.metric_dimension
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = var.hourly_input_token_limit
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_dashboard" "monitoring" {
  dashboard_name = "${var.name}-monitoring"
  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric", x = 0, y = 0, width = 12, height = 6
        properties = {
          title = "Requests, unanswered, rejected", view = "timeSeries", region = var.region, period = 300
          metrics = [
            [local.metric_namespace, "Requests", "Service", "runbook-agent", { stat = "Sum", label = "Requests" }],
            [local.metric_namespace, "Unanswered", "Service", "runbook-agent", { stat = "Sum", label = "Could not find in docs" }],
            [local.metric_namespace, "Unauthorized", "Service", "runbook-agent", { stat = "Sum", label = "Wrong token (401)" }],
            [local.metric_namespace, "BadRequest", "Service", "runbook-agent", { stat = "Sum", label = "Bad request (400)" }]
          ]
        }
      },
      {
        type = "metric", x = 12, y = 0, width = 12, height = 6
        properties = {
          title = "Tokens", view = "timeSeries", region = var.region, period = 300
          metrics = [
            [local.metric_namespace, "InputTokens", "Service", "runbook-agent", { stat = "Sum", label = "Input" }],
            [local.metric_namespace, "OutputTokens", "Service", "runbook-agent", { stat = "Sum", label = "Output" }]
          ]
        }
      },
      {
        type = "metric", x = 0, y = 6, width = 12, height = 6
        properties = {
          title = "Request time (ms)", view = "timeSeries", region = var.region, period = 300
          metrics = [
            [local.metric_namespace, "LatencyMs", "Service", "runbook-agent", { stat = "p50", label = "p50" }],
            [local.metric_namespace, "LatencyMs", "Service", "runbook-agent", { stat = "p95", label = "p95" }]
          ]
        }
      },
      {
        type = "metric", x = 12, y = 6, width = 12, height = 6
        properties = {
          title = "Lambda errors and model failures", view = "timeSeries", region = var.region, period = 300
          metrics = [
            ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.app.function_name, { stat = "Sum", label = "Lambda errors" }],
            [local.metric_namespace, "ModelErrors", "Service", "runbook-agent", { stat = "Sum", label = "Model call failed" }]
          ]
        }
      }
    ]
  })
}

output "dashboard_name" {
  value = aws_cloudwatch_dashboard.monitoring.dashboard_name
}
