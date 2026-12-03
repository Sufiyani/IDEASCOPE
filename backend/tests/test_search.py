"""Tests of tokenising, BM25 keyword ranking, RRF fusion and the in-memory index."""

from __future__ import annotations

import numpy as np

from app.ai.search import BM25, InMemoryIndex, rrf_fuse, tokenize

DOCS = {
    "dental": "Mobile app detects dental caries from periapical x-ray images",
    "legal": "Chatbot answers questions about Pakistani law for citizens",
    "skin": "App diagnoses skin disease from a photo of the skin",
}


def unit(*values: float) -> np.ndarray:
    vector = np.array(values, dtype=np.float32)
    return vector / np.linalg.norm(vector)


def index() -> InMemoryIndex:
    # hand-made 3-d vectors: one direction per topic
    vectors = np.vstack([unit(1, 0, 0), unit(0, 1, 0), unit(0, 0, 1)])
    return InMemoryIndex(ids=list(DOCS), texts=list(DOCS.values()), vectors=vectors)


def test_tokenize_lowercases_and_drops_short_words_and_stopwords():
    tokens = tokenize("The App DETECTS an X-ray of the tooth")
    assert "detects" in tokens and "tooth" in tokens and "ray" in tokens
    assert "the" not in tokens and "an" not in tokens and "x" not in tokens


def test_bm25_ranks_the_document_with_the_query_words_first():
    scores = BM25(list(DOCS.values())).scores("dental x-ray caries")
    assert int(np.argmax(scores)) == 0
    assert scores[1] == 0  # no shared word with the legal document


def test_rrf_rewards_ids_ranked_high_in_both_lists():
    fused = rrf_fuse([["a", "b", "c"], ["b", "a", "d"]])
    assert [doc_id for doc_id, _ in fused][:2] in (["a", "b"], ["b", "a"])
    assert dict(fused)["d"] < dict(fused)["a"]


def test_index_combines_keyword_and_semantic_results():
    hits = index().search("pakistani law chatbot", unit(0.1, 1, 0), top_k=2)
    assert hits[0].id == "legal"
    assert hits[0].keyword_rank == 1 and hits[0].semantic_rank == 1
    assert hits[0].cosine > 0.9


def test_semantic_match_without_shared_words_is_still_found():
    # Roman Urdu query: no English keyword matches, the vector points to "skin"
    hits = index().search("jild ki bimari", unit(0, 0, 1), top_k=1)
    assert hits[0].id == "skin"
    assert hits[0].keyword_rank is None


def test_exclude_ids_removes_the_query_project():
    hits = index().search("dental x-ray", unit(1, 0, 0), top_k=3, exclude_ids={"dental"})
    assert "dental" not in [h.id for h in hits]
