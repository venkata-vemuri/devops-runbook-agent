import json
from types import SimpleNamespace

import lambda_handler

SECRETS = {"anthropic_api_key": "unused", "access_token": "s3cret"}


class FakeClient:
    def __init__(self):
        self.calls = 0
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text="Use --previous [1].")],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )


def call(body, token="s3cret", client=None):
    event = {"headers": {"X-Access-Token": token}, "body": json.dumps(body)}
    return lambda_handler.handler(event, None, client=client or FakeClient(), secrets=SECRETS)


def test_valid_question_returns_answer_and_sources():
    resp = call({"question": "why is my pod in CrashLoopBackOff"})
    body = json.loads(resp["body"])
    assert resp["statusCode"] == 200
    assert "[1]" in body["answer"] and body["sources"]


def test_wrong_token_is_rejected_before_calling_the_model():
    client = FakeClient()
    resp = call({"question": "anything"}, token="nope", client=client)
    assert resp["statusCode"] == 401 and client.calls == 0


def test_bad_input_returns_400():
    assert call({"question": ""})["statusCode"] == 400
    assert call({"question": "x" * 501})["statusCode"] == 400
    event = {"headers": {"x-access-token": "s3cret"}, "body": "not json"}
    assert lambda_handler.handler(event, None, client=FakeClient(), secrets=SECRETS)["statusCode"] == 400
