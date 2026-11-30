from runbook_agent.mcp_server import format_results, search_runbooks
from runbook_agent.retriever import Retriever


def test_format_results_numbers_sources_for_citation():
    chunks = Retriever.from_dir("docs").search("Error acquiring the state lock", k=2)
    text = format_results(chunks)
    assert text.startswith("[1] (docs")
    assert "terraform-state-lock" in text


def test_format_results_empty():
    assert format_results([]) == "No matching runbook sections found."


def test_tool_returns_relevant_runbook_text():
    assert "kubectl describe pod" in search_runbooks("pod in CrashLoopBackOff")


def test_tool_has_no_match_for_unrelated_question():
    assert search_runbooks("zzzz qqqq") == "No matching runbook sections found."
