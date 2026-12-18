import json

import lambda_handler
from runbook_agent.agent import Answer
from runbook_agent.metrics import emit
from runbook_agent.retriever import Chunk

SECRETS = {"access_token": "right-token"}


def event(question="why is my pod crashing", token="right-token"):
    return {"headers": {"x-access-token": token}, "body": json.dumps({"question": question})}


def lines(capsys):
    return [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")]


def test_emit_writes_cloudwatch_embedded_metric_format(capsys):
    emit(InputTokens=120, LatencyMs=850)
    (line,) = lines(capsys)
    spec = line["_aws"]["CloudWatchMetrics"][0]
    assert spec["Namespace"] == "RunbookAgent" and spec["Dimensions"] == [["Service"]]
    assert {"Name": "LatencyMs", "Unit": "Milliseconds"} in spec["Metrics"]
    assert {"Name": "InputTokens", "Unit": "Count"} in spec["Metrics"]
    assert line["InputTokens"] == 120 and line["Service"] == "runbook-agent"


def test_emit_ignores_non_numbers(capsys):
    emit(Text="the question", Flag=True)
    assert capsys.readouterr().out == ""


def test_successful_request_emits_tokens_latency_and_answered(monkeypatch, capsys):
    monkeypatch.setattr(lambda_handler, "ask", lambda q, r, client=None: Answer(
        text="Check logs [1]", sources=[Chunk("a.md", "h", "t")], input_tokens=900, output_tokens=120))
    resp = lambda_handler.handler(event(), None, client=object(), secrets=SECRETS)
    assert resp["statusCode"] == 200
    (m,) = lines(capsys)
    assert (m["Requests"], m["InputTokens"], m["OutputTokens"], m["Unanswered"], m["SourcesCited"]) == (1, 900, 120, 0, 1)
    assert m["LatencyMs"] >= 0


def test_unanswered_is_counted(monkeypatch, capsys):
    monkeypatch.setattr(lambda_handler, "ask", lambda q, r, client=None: Answer(text="I could not find that in the docs.", sources=[]))
    lambda_handler.handler(event(), None, client=object(), secrets=SECRETS)
    assert lines(capsys)[0]["Unanswered"] == 1


def test_bad_token_counts_unauthorized_and_logs_no_secret(capsys):
    resp = lambda_handler.handler(event(token="guess-123"), None, client=object(), secrets=SECRETS)
    out = capsys.readouterr().out
    assert resp["statusCode"] == 401 and '"Unauthorized": 1.0' in out
    assert "guess-123" not in out and "right-token" not in out


def test_bad_request_counted(capsys):
    resp = lambda_handler.handler({"headers": {"x-access-token": "right-token"}, "body": "{}"}, None, client=object(), secrets=SECRETS)
    assert resp["statusCode"] == 400 and lines(capsys)[0]["BadRequest"] == 1


def test_question_text_is_never_logged(monkeypatch, capsys):
    monkeypatch.setattr(lambda_handler, "ask", lambda q, r, client=None: Answer(text="secret answer", sources=[]))
    lambda_handler.handler(event(question="my password is hunter2"), None, client=object(), secrets=SECRETS)
    out = capsys.readouterr().out
    assert "hunter2" not in out and "secret answer" not in out


def test_model_failure_is_counted_and_still_raises(monkeypatch, capsys):
    def boom(q, r, client=None):
        raise RuntimeError("api down")
    monkeypatch.setattr(lambda_handler, "ask", boom)
    try:
        lambda_handler.handler(event(), None, client=object(), secrets=SECRETS)
        raised = False
    except RuntimeError:
        raised = True
    assert raised and lines(capsys)[0]["ModelErrors"] == 1
