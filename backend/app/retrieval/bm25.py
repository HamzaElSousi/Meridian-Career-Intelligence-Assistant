from __future__ import annotations

import math
from collections import Counter


class BM25Index:
    """Okapi BM25 over an in-memory token corpus. Small on purpose."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_count = 0
        self.avgdl = 0.0
        self.tfs: list[Counter[str]] = []
        self.lengths: list[int] = []
        self.df: Counter[str] = Counter()

    def fit(self, documents: list[list[str]]) -> None:
        self.tfs = []
        self.lengths = []
        self.df = Counter()
        self.doc_count = len(documents)
        total = 0
        for tokens in documents:
            counts = Counter(tokens)
            self.tfs.append(counts)
            length = len(tokens)
            self.lengths.append(length)
            total += length
            self.df.update(counts.keys())
        self.avgdl = (total / self.doc_count) if self.doc_count else 0.0

    def score(self, query_tokens: list[str], doc_index: int) -> float:
        if not self.doc_count or not query_tokens:
            return 0.0
        counts = self.tfs[doc_index]
        length = self.lengths[doc_index]
        avgdl = self.avgdl or 1.0
        score = 0.0
        for token in set(query_tokens):
            tf = counts.get(token, 0)
            if tf == 0:
                continue
            df = self.df.get(token, 0)
            idf = math.log(1 + (self.doc_count - df + 0.5) / (df + 0.5))
            denom = tf + self.k1 * (1 - self.b + self.b * length / avgdl)
            score += idf * (tf * (self.k1 + 1)) / denom
        return score
