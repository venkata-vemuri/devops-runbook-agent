import pytest

from runbook_agent.agent import ask
from runbook_agent.llm import BedrockClient, make_client
from runbook_agent.retriever import Retriever


class FakeRuntime:
    """Stands in for boto3's bedrock-runtime client."""

    def __init__(self):
        self.kwargs = None

    def converse(self, **kwargs):
        self.kwargs = kwargs
        return {
            "output": {"message": {"role": "assistant", "content": [{"text": "Use --previous [1]."}]}},
            "usage": {"inputTokens": 120, "outputTokens": 15},
        }


def test_bedrock_adapter_maps_request_and_response():
    runtime = FakeRuntime()
    client = BedrockClient("test-model-id", runtime=runtime)
    resp = client.messages.create(
        model="ignored", max_tokens=300, system="be brief",
        messages=[{"role": "user", "content": "hi"}],
    )
    assert runtime.kwargs["modelId"] == "test-model-id"
    assert runtime.kwargs["system"] == [{"text": "be brief"}]
    assert runtime.kwargs["messages"] == [{"role": "user", "content": [{"text": "hi"}]}]
    assert runtime.kwargs["inferenceConfig"] == {"maxTokens": 300}
    assert resp.content[0].text == "Use --previous [1]."
    assert (resp.usage.input_tokens, resp.usage.output_tokens) == (120, 15)


def test_agent_works_through_the_bedrock_adapter():
    client = BedrockClient("test-model-id", runtime=FakeRuntime())
    answer = ask("why is my pod in CrashLoopBackOff", Retriever.from_dir("docs"), client=client)
    assert "[1]" in answer.text and answer.input_tokens == 120 and answer.sources


def test_bedrock_requires_a_model_id(monkeypatch):
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)
    with pytest.raises(ValueError):
        make_client("bedrock")


def test_unknown_provider_is_rejected():
    with pytest.raises(ValueError):
        make_client("nope")
