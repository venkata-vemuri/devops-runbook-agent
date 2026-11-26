"""Check retrieval only (no API key, no cost): is the expected file in the top-k results?

Run from the project root:  python evals/run_retrieval_eval.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runbook_agent.retriever import Retriever  # noqa: E402

K = 4


def main() -> int:
    questions = json.loads(Path("evals/questions.json").read_text(encoding="utf-8"))
    retriever = Retriever.from_dir("docs")
    passed = 0
    for item in questions:
        results = retriever.search(item["question"], k=K)
        files = [Path(c.source).name for c in results]
        expect = item["expect_source"]
        ok = (not files) if expect is None else (expect in files)
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {item['question']}")
        if not ok:
            print(f"      expected {expect!r}, got {files}")
    print(f"\n{passed}/{len(questions)} passed")
    return 0 if passed == len(questions) else 1


if __name__ == "__main__":
    raise SystemExit(main())
