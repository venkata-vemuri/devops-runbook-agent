"""Offline tests for the triage eval's own checking logic (no API key, no cost)."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location("run_triage_eval", Path("evals/run_triage_eval.py"))
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

SOURCES = [SimpleNamespace(source="docs/high-cpu-alert.md", heading="Mitigate")]
GOOD = ("Likely cause: new release [1].\nEvidence: [1]\nNext steps:\n1. Roll back the release.\n"
        "Needs human approval: yes")
CASE = {"alert": "x", "expect_source": "high-cpu-alert.md", "must_contain": ["roll back"]}


def answer(text, sources=SOURCES):
    return SimpleNamespace(text=text, sources=sources)


def test_good_answer_passes():
    assert ev.check(CASE, answer(GOOD)) == []


def test_missing_approval_line_fails():
    problems = ev.check(CASE, answer(GOOD.replace("Needs human approval: yes", "")))
    assert any("approval" in p for p in problems)


def test_wrong_or_missing_citation_fails():
    problems = ev.check(CASE, answer(GOOD.replace("[1]", "")))
    assert any("citation" in p or "cited" in p for p in problems)


def test_missing_fact_fails():
    problems = ev.check({**CASE, "must_contain": ["force-unlock"]}, answer(GOOD))
    assert any("force-unlock" in p for p in problems)


def test_out_of_scope_needs_refusal_without_citations():
    case = {"alert": "x", "expect_source": None}
    assert ev.check(case, answer("I could not find that in the docs.", [])) == []
    assert ev.check(case, answer("Likely cause: disk [1].")) != []


def test_every_case_in_the_file_is_well_formed():
    import json
    cases = json.loads(Path("evals/triage_cases.json").read_text(encoding="utf-8"))
    assert len(cases) >= 10 and all("alert" in c and "expect_source" in c for c in cases)
