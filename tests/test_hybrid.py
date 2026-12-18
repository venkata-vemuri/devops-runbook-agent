import numpy as np

from runbook_agent.hybrid import EmbeddingRetriever, HybridRetriever, reciprocal_rank_fusion
from runbook_agent.retriever import Chunk

CHUNKS = [Chunk("a.md", "crash", "pod crashloopbackoff restarts"),
          Chunk("b.md", "disk", "no space left on device"),
          Chunk("c.md", "dns", "no such host lookup failed")]

# A fake "meaning" space: 'container dying' is close to the crash chunk without sharing any word with it.
MEANING = {"crash": [1, 0, 0], "disk": [0, 1, 0], "dns": [0, 0, 1]}
PHRASES = {"container keeps dying": [0.9, 0.1, 0.0], "server is out of room": [0.1, 0.9, 0.0]}


def fake_embed(texts):
    out = []
    for t in texts:
        low = t.lower()
        vec = next((v for k, v in {**MEANING, **PHRASES}.items() if k in low), [0.3, 0.3, 0.3])
        out.append(np.array(vec, dtype=float))
    return out


def test_rrf_rewards_chunks_near_the_top_of_either_list():
    assert reciprocal_rank_fusion([[0, 1, 2], [2, 1, 0]])[0] in (0, 2)
    assert reciprocal_rank_fusion([[0, 1], [0, 1]]) == [0, 1]
    assert reciprocal_rank_fusion([[], [1]]) == [1]


def test_embeddings_find_meaning_without_shared_words():
    r = EmbeddingRetriever(CHUNKS, fake_embed)
    assert r.search("container keeps dying", k=1)[0].source == "a.md"


def test_bm25_alone_misses_the_paraphrase_but_hybrid_finds_it():
    from runbook_agent.retriever import Retriever
    assert Retriever(CHUNKS).search("container keeps dying", k=1) == []
    assert HybridRetriever(CHUNKS, fake_embed).search("container keeps dying", k=1)[0].source == "a.md"


def test_hybrid_still_uses_exact_words():
    assert HybridRetriever(CHUNKS, fake_embed).search("no such host", k=1)[0].source == "c.md"


def test_empty_corpus():
    assert HybridRetriever([], fake_embed).search("anything") == []
