from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.domain import Chunk
from app.retrieval.bm25 import BM25Index
from app.retrieval.tfidf import TfidfIndex
from app.retrieval.tokenize import tokenize


@dataclass
class Hit:
    chunk: Chunk
    score: float
    bm25: float
    vector: float


class HybridIndex:
    """BM25 plus TF-IDF cosine. The corpus of a resume and a few postings fits in memory."""

    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self._bm25 = BM25Index()
        self._tfidf = TfidfIndex()
        self._token_docs: list[list[str]] = []

    def rebuild(self, chunks: list[Chunk]) -> None:
        self.chunks = list(chunks)
        self._token_docs = [_indexed_tokens(chunk) for chunk in self.chunks]
        self._bm25.fit(self._token_docs)
        self._tfidf.fit(self._token_docs)

    def search(
        self,
        query: str,
        k: int = 8,
        predicate: Callable[[Chunk], bool] | None = None,
    ) -> list[Hit]:
        if not self.chunks or k <= 0:
            return []
        indexes = [
            index
            for index, chunk in enumerate(self.chunks)
            if predicate is None or predicate(chunk)
        ]
        if not indexes:
            return []
        query_tokens = tokenize(query)
        if not query_tokens:
            return [
                Hit(chunk=self.chunks[index], score=0.0, bm25=0.0, vector=0.0)
                for index in indexes[:k]
            ]
        bm25_scores = [self._bm25.score(query_tokens, index) for index in indexes]
        vector_scores = self._tfidf.scores(query_tokens, indexes)
        bm25_norm = _minmax(bm25_scores)
        vector_norm = _minmax(vector_scores)
        hits = [
            Hit(
                chunk=self.chunks[index],
                score=round(0.6 * bm25_norm[pos] + 0.4 * vector_norm[pos], 4),
                bm25=round(bm25_scores[pos], 4),
                vector=round(vector_scores[pos], 4),
            )
            for pos, index in enumerate(indexes)
        ]
        hits.sort(key=lambda hit: (-hit.score, hit.chunk.document_id, hit.chunk.ordinal))
        return hits[:k]


def _indexed_tokens(chunk: Chunk) -> list[str]:
    return tokenize(f"{chunk.title}\n{chunk.section}\n{chunk.text}")


def _minmax(values: list[float]) -> list[float]:
    if not values:
        return []
    low = min(values)
    high = max(values)
    if high - low < 1e-9:
        return [0.0 if high <= 0 else 1.0 for _ in values]
    return [(value - low) / (high - low) for value in values]
