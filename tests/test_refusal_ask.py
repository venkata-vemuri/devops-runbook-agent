from types import SimpleNamespace

from runbook_agent.agent import SYSTEM, ask
from runbook_agent.retriever import Retriever


def client_saying(text):
    usage = SimpleNamespace(input_tokens=10, output_tokens=5)
    reply = SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], usage=usage)
    return SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: reply))


def test_refusal_returns_no_sources_even_though_chunks_were_retrieved():
    r = Retriever.from_dir("docs")
    answer = ask("pod restarts and disk and dns", r, client=client_saying("I could not find that in the docs."))
    assert answer.sources == []


def test_real_answer_keeps_its_sources():
    r = Retriever.from_dir("docs")
    answer = ask("pod in crashloopbackoff", r, client=client_saying("Run kubectl logs --previous [1]."))
    assert answer.sources


def test_prompt_tells_the_model_to_cite_nothing_when_refusing():
    assert "give no citations and do not name or list the sources" in SYSTEM.replace("\n", " ")
