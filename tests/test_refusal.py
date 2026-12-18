from types import SimpleNamespace

from runbook_agent.agentloop import ASK_SYSTEM, TRIAGE_SYSTEM, run_agent
from runbook_agent.retriever import Retriever

USAGE = SimpleNamespace(input_tokens=50, output_tokens=10)


def tool_call(query):
    block = SimpleNamespace(type="tool_use", id="t1", name="search_runbooks", input={"query": query})
    return SimpleNamespace(content=[block], usage=USAGE, stop_reason="tool_use")


def final(text):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], usage=USAGE, stop_reason="end_turn")


class Scripted:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.messages = SimpleNamespace(create=lambda **kw: self.responses.pop(0))


def test_refusal_carries_no_sources_even_after_a_search_returned_chunks():
    client = Scripted(tool_call("disk full"), final("I could not find that in the docs."))
    answer = run_agent("something not covered", Retriever.from_dir("docs"), client=client)
    assert answer.sources == []


def test_a_real_answer_keeps_its_sources():
    client = Scripted(tool_call("crashloopbackoff"), final("Check logs with --previous [1]."))
    assert run_agent("pod restarts", Retriever.from_dir("docs"), client=client).sources


def test_both_prompts_tell_the_model_to_cite_nothing_when_refusing():
    for prompt in (ASK_SYSTEM, TRIAGE_SYSTEM):
        assert "give no citations and do not name or list the runbooks" in prompt
