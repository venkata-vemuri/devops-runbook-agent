"""Embedding and hybrid retrieval, kept in its own module so the BM25 retriever stays untouched.
An embedder is any function that turns a list of strings into a list of vectors, so tests can use a fake one."""
from pathlib import Path

import numpy as np

from runbook_agent.retriever import Chunk, Retriever, load_chunks


class FastEmbedder:
    """Small local model (ONNX, no API key). Imported lazily so the rest of the project does not need it."""
    def __init__(self, name: str = "BAAI/bge-small-en-v1.5"):
        from fastembed import TextEmbedding
        self._model = TextEmbedding(name)

    def __call__(self, texts: list[str]) -> list:
        return [np.asarray(v, dtype=float) for v in self._model.embed(texts)]


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n else v


class EmbeddingRetriever:
    def __init__(self, chunks: list[Chunk], embed):
        self.chunks, self.embed = chunks, embed
        self._matrix = np.array([_unit(v) for v in embed([f"{c.heading}. {c.text}" for c in chunks])]) if chunks else None

    def ranked(self, query: str) -> list[int]:
        """All chunk indexes, best first."""
        if self._matrix is None:
            return []
        scores = self._matrix @ _unit(self.embed([query])[0])
        return sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

    def search(self, query: str, k: int = 4) -> list[Chunk]:
        return [self.chunks[i] for i in self.ranked(query)[:k]]


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Merge several rankings. A chunk that is near the top of either list ends up near the top."""
    score: dict[int, float] = {}
    for ranking in rankings:
        for pos, idx in enumerate(ranking):
            score[idx] = score.get(idx, 0.0) + 1.0 / (k + pos + 1)
    return sorted(score, key=lambda i: score[i], reverse=True)


class HybridRetriever:
    def __init__(self, chunks: list[Chunk], embed):
        self.chunks = chunks
        self.bm25 = Retriever(chunks)
        self.emb = EmbeddingRetriever(chunks, embed)

    @classmethod
    def from_dir(cls, docs_dir: str | Path, embed) -> "HybridRetriever":
        return cls(load_chunks(docs_dir), embed)

    def _bm25_ranked(self, query: str) -> list[int]:
        if not self.bm25._index:
            return []
        from runbook_agent.retriever import tokenize
        scores = self.bm25._index.get_scores(tokenize(query))
        return [i for i in sorted(range(len(scores)), key=lambda i: scores[i], reverse=True) if scores[i] > 0]

    def search(self, query: str, k: int = 4) -> list[Chunk]:
        fused = reciprocal_rank_fusion([self._bm25_ranked(query), self.emb.ranked(query)])
        return [self.chunks[i] for i in fused[:k]]
