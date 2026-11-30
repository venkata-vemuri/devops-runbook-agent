"""Answer-quality eval. Calls Claude, so it needs ANTHROPIC_API_KEY and costs a few pence.

In-scope: answer cites a source, cited sources include the expected runbook,
and the answer contains the required facts (case-insensitive).
Out-of-scope (expect_source is null): the agent refuses with
'I could not find that in the docs' and gives no citations.

Run from the project root:  python evals/run_answer_eval.py
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runbook_agent.agent import ask  # noqa: E402
from runbook_agent.retriever import Retriever  # noqa: E402

REFUSAL = "could not find that in the docs"


def check(case: dict, answer) -> list[str]:
    problems = []
    text = answer.text.lower()
    expect = case["expect_source"]

    if expect is None:
        if REFUSAL not in text:
            problems.append("expected a refusal but the agent answered")
        if re.search(r"\[\d+\]", answer.text):
            problems.append("refusal should not contain citations")
        return problems

    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer.text)}
    if not cited:
        problems.append("no citations in the answer")
    cited_files = {Path(answer.sources[n - 1].source).name for n in cited if 0 < n <= len(answer.sources)}
    if expect not in cited_files:
        problems.append(f"expected a citation to {expect}, cited {sorted(cited_files) or 'nothing'}")
    for fact in case.get("must_contain", []):
        if fact.lower() not in text:
            problems.append(f"missing expected fact: {fact!r}")
    if REFUSAL in text:
        problems.append("refused a question the docs cover")
    return problems


def main(client=None) -> int:
    cases = json.loads(Path("evals/answer_cases.json").read_text(encoding="utf-8"))
    retriever = Retriever.from_dir("docs")
    passed = 0
    for case in cases:
        answer = ask(case["question"], retriever, client=client)
        problems = check(case, answer)
        passed += not problems
        print(f"{'PASS' if not problems else 'FAIL'}  {case['question']}")
        for p in problems:
            print(f"      - {p}")
    print(f"\n{passed}/{len(cases)} passed")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())