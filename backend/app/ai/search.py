"""Hybrid search: keyword search + meaning (semantic) search, merged with RRF.

- Keyword search finds documents that share words with the query (BM25 here;
  PostgreSQL full-text search in the database version).
- Semantic search finds documents with the same meaning even when the words
  differ (cosine similarity of BGE-M3 vectors; pgvector in the database version).
- Reciprocal Rank Fusion (RRF) merges the two ranked lists. A document gets
  1 / (k + rank) from each list it appears in, so documents ranked high by both
  searches come first. RRF uses only ranks, so the two score scales never need
  to be compared.

This in-memory version is used by the AI test script before the database
exists. `rrf_fuse` is reused unchanged once the two searches run in PostgreSQL.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

RRF_K = 60
CANDIDATES_PER_SEARCH = 20

# fmt: off
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "will",
    "can", "has", "have", "its", "into", "their", "they", "which", "such", "also",
    "using", "used", "use", "based", "system", "project", "through", "provides",
    "provide", "users", "user", "while", "more", "than", "our", "these", "allows",
    "help", "helps", "app", "application", "platform",
}
# fmt: on


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if len(w) > 2 and w not in STOPWORDS]


class BM25:
    """Classic keyword ranking: rare words that appear often in a document count most."""

    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(d)) for d in documents]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg_length = sum(self.lengths) / max(len(self.docs), 1)
        doc_freq = Counter(word for d in self.docs for word in d)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - df + 0.5) / (df + 0.5)) for w, df in doc_freq.items()}

    def scores(self, query: str) -> np.ndarray:
        terms = tokenize(query)
        result = np.zeros(len(self.docs), dtype=np.float32)
        for i, doc in enumerate(self.docs):
            norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avg_length)
            for term in terms:
                tf = doc.get(term, 0)
                if tf:
                    result[i] += self.idf[term] * tf * (self.k1 + 1) / (tf + norm)
        return result


def rrf_fuse(rankings: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Merge ranked lists of ids into one list of (id, fused score), best first."""
    fused: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(fused.items(), key=lambda item: item[1], reverse=True)


@dataclass
class SearchHit:
    id: str
    rrf_score: float
    cosine: float  # semantic similarity, 0..1 in practice; used later by the similarity score
    keyword_rank: int | None
    semantic_rank: int | None


@dataclass
class InMemoryIndex:
    """Past projects held in memory: ids, texts and their unit-length vectors."""

    ids: list[str]
    texts: list[str]
    vectors: np.ndarray
    _bm25: BM25 = field(init=False, repr=False)

    def __post_init__(self):
        self._bm25 = BM25(self.texts)

    def search(
        self,
        query_text: str,
        query_vector: np.ndarray,
        top_k: int = 5,
        exclude_ids: set[str] | None = None,
    ) -> list[SearchHit]:
        exclude_ids = exclude_ids or set()
        allowed = [i for i, doc_id in enumerate(self.ids) if doc_id not in exclude_ids]

        cosines = self.vectors @ query_vector
        keyword = self._bm25.scores(query_text)

        semantic_order = sorted(allowed, key=lambda i: cosines[i], reverse=True)[
            :CANDIDATES_PER_SEARCH
        ]
        keyword_order = [
            i for i in sorted(allowed, key=lambda i: keyword[i], reverse=True) if keyword[i] > 0
        ]
        keyword_order = keyword_order[:CANDIDATES_PER_SEARCH]

        semantic_ids = [self.ids[i] for i in semantic_order]
        keyword_ids = [self.ids[i] for i in keyword_order]
        position = {doc_id: i for i, doc_id in enumerate(self.ids)}

        hits = []
        for doc_id, score in rrf_fuse([keyword_ids, semantic_ids])[:top_k]:
            hits.append(
                SearchHit(
                    id=doc_id,
                    rrf_score=score,
                    cosine=float(cosines[position[doc_id]]),
                    keyword_rank=keyword_ids.index(doc_id) + 1 if doc_id in keyword_ids else None,
                    semantic_rank=semantic_ids.index(doc_id) + 1
                    if doc_id in semantic_ids
                    else None,
                )
            )
        return hits
