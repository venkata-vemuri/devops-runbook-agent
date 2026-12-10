from types import SimpleNamespace

from runbook_agent.agentloop import run_agent, triage
from runbook_agent.llm import BedrockClient
from runbook_agent.retriever import Retriever

USAGE = SimpleNamespace(input_tokens=50, output_tokens=10)


def tool_call(query, call_id="t1"):
    block = SimpleNamespace(type="tool_use", id=call_id, name="search_runbooks", input={"query": query})
    return SimpleNamespace(content=[block], usage=USAGE, stop_reason="tool_use")


def final(text):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], usage=USAGE, stop_reason="end_turn")


class ScriptedClient:
    """Returns pre-written responses and records what the agent sent."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self.responses.pop(0)


def test_agent_searches_then_answers_with_citations_and_summed_tokens():
    client = ScriptedClient(tool_call("crashloopbackoff"), final("Check logs with --previous [1]."))
    answer = run_agent("pod keeps restarting", Retriever.from_dir("docs"), client=client)
    assert "[1]" in answer.text and answer.sources
    assert (answer.input_tokens, answer.output_tokens) == (100, 20)
    result = client.calls[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and "kubernetes-crashloop" in result["content"]


def test_agent_can_answer_without_searching():
    client = ScriptedClient(final("I could not find that in the docs."))
    answer = run_agent("what is the meaning of life", Retriever.from_dir("docs"), client=client)
    assert answer.sources == [] and len(client.calls) == 1


def test_agent_stops_after_too_many_searches():
    client = ScriptedClient(*[tool_call("x", f"t{i}") for i in range(10)])
    answer = run_agent("loop forever", Retriever.from_dir("docs"), client=client, max_steps=3)
    assert "stopped" in answer.text and len(client.calls) == 4


def test_unknown_tool_and_long_queries_are_contained():
    odd = SimpleNamespace(type="tool_use", id="t9", name="delete_everything", input={})
    client = ScriptedClient(SimpleNamespace(content=[odd], usage=USAGE, stop_reason="tool_use"), final("ok"))
    run_agent("x", Retriever.from_dir("docs"), client=client)
    assert "Unknown tool" in client.calls[1]["messages"][-1]["content"][0]["content"]
    client = ScriptedClient(tool_call("a" * 5000), final("ok"))
    run_agent("x", Retriever.from_dir("docs"), client=client)


def test_triage_uses_the_triage_prompt_and_alert_text():
    client = ScriptedClient(tool_call("high cpu"), final("Likely cause: load [1]\nNeeds human approval: yes"))
    answer = triage("ALERT: CPU 95% on web-01 for 10 minutes", Retriever.from_dir("docs"), client=client)
    assert "Needs human approval" in client.calls[0]["system"]
    assert "CPU 95%" in client.calls[0]["messages"][0]["content"]
    assert "approval" in answer.text


class FakeRuntime:
    def __init__(self):
        self.requests = []
        self.replies = [
            {"output": {"message": {"role": "assistant", "content": [
                {"toolUse": {"toolUseId": "abc", "name": "search_runbooks", "input": {"query": "cpu"}}}]}},
             "stopReason": "tool_use", "usage": {"inputTokens": 30, "outputTokens": 5}},
            {"output": {"message": {"role": "assistant", "content": [{"text": "Check top [1]."}]}},
             "stopReason": "end_turn", "usage": {"inputTokens": 40, "outputTokens": 8}},
        ]

    def converse(self, **kwargs):
        self.requests.append(kwargs)
        return self.replies.pop(0)


def test_agent_loop_works_through_the_bedrock_adapter():
    runtime = FakeRuntime()
    client = BedrockClient("test-model-id", runtime=runtime)
    answer = run_agent("server cpu is high", Retriever.from_dir("docs"), client=client)
    assert "[1]" in answer.text and answer.input_tokens == 70
    first, second = runtime.requests
    assert first["toolConfig"]["tools"][0]["toolSpec"]["name"] == "search_runbooks"
    sent = second["messages"]
    assert "toolUse" in sent[1]["content"][0]
    assert sent[2]["content"][0]["toolResult"]["toolUseId"] == "abc"


def test_empty_text_block_next_to_a_tool_call_is_not_sent_back():
    """Regression: the API rejects empty text blocks, and the model can emit one before a tool call."""
    call = tool_call("high cpu")
    call.content.insert(0, SimpleNamespace(type="text", text=""))
    client = ScriptedClient(call, final("Likely cause: load [1]\nNeeds human approval: yes"))
    run_agent("x", Retriever.from_dir("docs"), client=client)
    assistant = client.calls[1]["messages"][1]["content"]
    assert [b["type"] for b in assistant] == ["tool_use"]


def test_blank_final_answer_gets_a_message_not_an_empty_string():
    client = ScriptedClient(final("   "))
    assert run_agent("x", Retriever.from_dir("docs"), client=client).text == "The model returned no answer."
