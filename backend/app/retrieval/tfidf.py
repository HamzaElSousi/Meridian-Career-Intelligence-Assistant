from __future__ import annotations

import math
from collections import Counter

import numpy as np

from app.retrieval.tokenize import tokenize


class TfidfIndex:
    """Sublinear TF-IDF with L2-normalized rows. This is the local vector leg."""

    def __init__(self) -> None:
        self.idf: dict[str, float] = {}
        self.matrix = np.zeros((0, 0), dtype=np.float32)
        self.vocabulary: dict[str, int] = {}

    def fit(self, documents: list[list[str]]) -> None:
        self.doc_count = len(documents)
        df: Counter[str] = Counter()
        for tokens in documents:
            df.update(set(tokens))
        vocab = sorted(df)
        self.vocabulary = {term: index for index, term in enumerate(vocab)}
        n_docs = max(self.doc_count, 1)
        self.idf = {
            term: math.log((1 + n_docs) / (1 + freq)) + 1.0 for term, freq in df.items()
        }
        matrix = np.zeros((len(documents), len(vocab)), dtype=np.float32)
        for row, tokens in enumerate(documents):
            matrix[row] = self._vector(tokens)
        self.matrix = matrix

    def scores(self, query_tokens: list[str], row_indexes: list[int]) -> list[float]:
        if not row_indexes or not self.vocabulary or not query_tokens:
            return [0.0 for _ in row_indexes]
        query = self._vector(query_tokens)
        if not np.any(query):
            return [0.0 for _ in row_indexes]
        rows = self.matrix[row_indexes]
        sims = rows @ query
        return [float(value) for value in sims]

    def _vector(self, tokens: list[str]) -> np.ndarray:
        vec = np.zeros(len(self.vocabulary), dtype=np.float32)
        if not tokens or not self.vocabulary:
            return vec
        counts = Counter(token for token in tokens if token in self.vocabulary)
        if not counts:
            return vec
        for token, count in counts.items():
            tf = 1.0 + math.log(count)
            vec[self.vocabulary[token]] = tf * self.idf.get(token, 0.0)
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec


def tokens_for(text: str) -> list[str]:
    return tokenize(text)
