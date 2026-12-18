"""AWS Lambda entry point: POST /ask {"question": "..."} behind an API Gateway HTTP API."""
import base64
import hmac
import json
import os
import time

from runbook_agent.agent import ask
from runbook_agent.llm import make_client
from runbook_agent.metrics import emit
from runbook_agent.retriever import Retriever

MAX_QUESTION_CHARS = 500
DOCS_DIR = os.environ.get("RUNBOOK_DOCS", "docs")

_retriever = Retriever.from_dir(DOCS_DIR)  # built once per cold start
_state: dict = {}


def _secrets() -> dict:
    """Read the access token (and the Anthropic key, when used) from Secrets Manager once per container."""
    if "secrets" not in _state:
        import boto3  # provided by the Lambda runtime; imported lazily so tests need no boto3

        client = boto3.client("secretsmanager")
        raw = client.get_secret_value(SecretId=os.environ["SECRET_ARN"])["SecretString"]
        _state["secrets"] = json.loads(raw)
    return _state["secrets"]


def _response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body),
    }


def handler(event, context, client=None, secrets=None):
    started = time.perf_counter()
    secrets = secrets or _secrets()

    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    supplied = headers.get("x-access-token", "")
    if not hmac.compare_digest(supplied.encode(), secrets["access_token"].encode()):
        emit(Unauthorized=1)
        return _response(401, {"error": "unauthorized"})

    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8", errors="replace")
    try:
        question = str(json.loads(raw).get("question", "")).strip()
    except (ValueError, AttributeError):
        emit(BadRequest=1)
        return _response(400, {"error": "body must be JSON like {\"question\": \"...\"}"})
    if not question or len(question) > MAX_QUESTION_CHARS:
        emit(BadRequest=1)
        return _response(400, {"error": f"question must be 1-{MAX_QUESTION_CHARS} characters"})

    client = client or make_client(api_key=secrets.get("anthropic_api_key"))
    try:
        answer = ask(question, _retriever, client=client)
    except Exception:
        emit(ModelErrors=1)
        raise  # unchanged behaviour: the Lambda still reports an error
    emit(
        Requests=1,
        InputTokens=answer.input_tokens,
        OutputTokens=answer.output_tokens,
        LatencyMs=round((time.perf_counter() - started) * 1000),
        Unanswered=int("could not find that in the docs" in answer.text.lower()),
        SourcesCited=len(answer.sources),
    )
    return _response(200, {
        "answer": answer.text,
        "sources": [{"source": c.source, "heading": c.heading} for c in answer.sources],
        "tokens": {"input": answer.input_tokens, "output": answer.output_tokens},
    })
