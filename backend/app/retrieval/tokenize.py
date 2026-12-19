from __future__ import annotations

import re

_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "at", "by",
    "from", "as", "is", "are", "was", "were", "be", "been", "being", "this", "that",
    "these", "those", "it", "its", "into", "over", "under", "than", "then", "so",
    "if", "but", "not", "no", "we", "you", "your", "our", "their", "they", "i", "me",
    "my", "who", "what", "when", "where", "how", "which", "will", "can", "may",
    "should", "would", "about", "across", "also", "using", "use", "used", "via",
    "per", "each", "other", "such", "within", "without", "between", "after", "before",
    "have", "has", "had", "do", "does", "did", "work", "worked", "working", "role",
    "team", "including", "include", "based", "new", "own", "able", "well", "more",
    "most", "least", "very", "just", "like", "experience", "experienced",
}

_CANON = {
    "k8s": "kubernetes",
    "postgres": "postgresql",
    "nodejs": "node",
    "node.js": "node",
}


def tokenize(text: str) -> list[str]:
    lowered = text.lower().replace("c++", "cplusplus").replace("node.js", "nodejs")
    raw_tokens = re.findall(r"[a-z0-9][a-z0-9+#./-]*", lowered)
    tokens: list[str] = []
    for raw in raw_tokens:
        token = raw.strip("./-")
        token = _CANON.get(token, token)
        if len(token) < 2 or token in _STOPWORDS:
            continue
        tokens.append(token)
    return tokens
