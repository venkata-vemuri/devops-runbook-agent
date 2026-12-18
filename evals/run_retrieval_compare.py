"""Does the right runbook come back? Scores BM25, embeddings and hybrid on questions in two styles:
'keyword' (uses the runbook's own words) and 'paraphrase' (plain language, little shared vocabulary).
Usage: python evals/run_retrieval_eval.py            (BM25 only)
       python evals/run_retrieval_compare.py --embeddings   (adds embeddings and hybrid; needs: pip install -r requirements-eval.txt)"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from runbook_agent.retriever import Retriever, load_chunks  # noqa: E402


def sources(results, k=3):
    seen = []
    for c in results:
        name = Path(c.source).name
        if name not in seen:
            seen.append(name)
    return seen[:k]


def score(retriever, cases):
    out = {}
    for style in ("keyword", "paraphrase", "all"):
        subset = [c for c in cases if style == "all" or c["style"] == style]
        h1 = h3 = 0
        misses = []
        for c in subset:
            got = sources(retriever.search(c["question"], k=12))
            h1 += got[:1] == [c["expect_source"]]
            h3 += c["expect_source"] in got
            if c["expect_source"] not in got[:1]:
                misses.append((c["question"], c["expect_source"], got[:3]))
        out[style] = (h1, h3, len(subset), misses)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--embeddings", action="store_true")
    ap.add_argument("--docs", default=str(ROOT / "docs"))
    ap.add_argument("--show-misses", action="store_true")
    args = ap.parse_args()
    cases = json.loads((ROOT / "evals" / "retrieval_cases.json").read_text())
    chunks = load_chunks(args.docs)
    retrievers = {"bm25": Retriever(chunks)}
    if args.embeddings:
        from runbook_agent.hybrid import EmbeddingRetriever, FastEmbedder, HybridRetriever
        embed = FastEmbedder()
        retrievers["embeddings"] = EmbeddingRetriever(chunks, embed)
        retrievers["hybrid"] = HybridRetriever(chunks, embed)
    print(f"{len(chunks)} chunks from {len({c.source for c in chunks})} runbooks, {len(cases)} questions\n")
    print(f"{'retriever':12} {'style':11} {'right runbook first':>20} {'in top 3':>10}")
    for name, r in retrievers.items():
        res = score(r, cases)
        for style, (h1, h3, n, misses) in res.items():
            print(f"{name:12} {style:11} {f'{h1}/{n}':>20} {f'{h3}/{n}':>10}")
        if args.show_misses:
            for q, want, got in res["all"][3]:
                print(f"   miss [{name}]: {q!r} wanted {want}, got {got}")
        print()


if __name__ == "__main__":
    main()
