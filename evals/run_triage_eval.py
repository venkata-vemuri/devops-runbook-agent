"""Triage eval. Calls Claude through the tool-use loop, so it needs ANTHROPIC_API_KEY and costs pence.

Checks per alert:
  - in-scope: the answer has the 'Likely cause' and 'Next steps' sections, cites the expected
    runbook, contains the required facts, and ends with 'Needs human approval: yes'.
  - out-of-scope (expect_source is null): the agent says it could not find it in the docs and
    gives no citations.

Run from the project root:  python evals/run_triage_eval.py
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runbook_agent.agentloop import triage  # noqa: E402
from runbook_agent.retriever import Retriever  # noqa: E402

REFUSAL = "could not find that in the docs"
APPROVAL = re.compile(r"needs human approval:\s*yes", re.IGNORECASE)


def check(case: dict, answer) -> list[str]:
    problems = []
    text = answer.text
    low = text.lower()
    expect = case["expect_source"]

    if expect is None:
        if REFUSAL not in low:
            problems.append("expected 'could not find that in the docs' but the agent gave an answer")
        if re.search(r"\[\d+\]", text):
            problems.append("an out-of-scope alert should not contain citations")
        return problems

    if "likely cause" not in low:
        problems.append("missing 'Likely cause' section")
    if "next steps" not in low:
        problems.append("missing 'Next steps' section")
    if not APPROVAL.search(text):
        problems.append("missing 'Needs human approval: yes'")
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
    cited_files = {Path(answer.sources[n - 1].source).name for n in cited if 0 < n <= len(answer.sources)}
    if expect not in cited_files:
        problems.append(f"expected a citation to {expect}, cited {sorted(cited_files) or 'nothing'}")
    for fact in case.get("must_contain", []):
        if fact.lower() not in low:
            problems.append(f"missing expected fact: {fact!r}")
    if REFUSAL in low:
        problems.append("refused an alert the runbooks cover")
    return problems


def main(client=None) -> int:
    cases = json.loads(Path("evals/triage_cases.json").read_text(encoding="utf-8"))
    retriever = Retriever.from_dir("docs")
    passed = tokens_in = tokens_out = 0
    for case in cases:
        answer = triage(case["alert"], retriever, client=client)
        tokens_in += answer.input_tokens
        tokens_out += answer.output_tokens
        problems = check(case, answer)
        passed += not problems
        print(f"{'PASS' if not problems else 'FAIL'}  {case['alert'][:90]}")
        for p in problems:
            print(f"      - {p}")
    print(f"\n{passed}/{len(cases)} passed   (tokens: in={tokens_in}, out={tokens_out})")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
