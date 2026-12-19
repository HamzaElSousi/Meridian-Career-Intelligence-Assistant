from __future__ import annotations

import re

_ABBREVIATIONS = {"mr", "ms", "dr", "e.g", "i.e", "u.s"}


def split_sentences(text: str) -> list[str]:
    """Split on sentence punctuation, keeping periods that sit inside quotes."""
    cleaned = " ".join(text.replace("\n", " ").split())
    if not cleaned:
        return []
    parts: list[str] = []
    buf: list[str] = []
    in_quote = False
    for index, char in enumerate(cleaned):
        buf.append(char)
        if char == '"':
            in_quote = not in_quote
            continue
        if char in ".!?" and not in_quote:
            nxt = cleaned[index + 1] if index + 1 < len(cleaned) else ""
            if nxt == "" or nxt.isspace():
                sentence = "".join(buf).strip()
                if sentence:
                    parts.append(sentence)
                buf = []
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return _merge_abbreviations(parts)


def _merge_abbreviations(parts: list[str]) -> list[str]:
    merged: list[str] = []
    for part in parts:
        if merged:
            tail = merged[-1].rstrip(".").split()[-1].lower() if merged[-1].split() else ""
            if tail in _ABBREVIATIONS:
                merged[-1] = f"{merged[-1]} {part}"
                continue
        merged.append(part)
    return merged


def iter_answer_sentences(answer: str) -> list[str]:
    sentences: list[str] = []
    for raw_line in answer.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line = re.sub(r"^[-*]\s+", "", line)
        line = re.sub(r"^\d+\.\s+", "", line)
        pieces = split_sentences(line)
        sentences.extend(pieces or [line])
    return sentences
