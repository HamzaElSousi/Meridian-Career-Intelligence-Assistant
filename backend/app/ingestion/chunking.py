from __future__ import annotations

import re

from app.domain import Chunk, Document

_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*$")

_SECTION_ALIASES = {
    "summary": "summary",
    "professional summary": "summary",
    "profile": "summary",
    "objective": "summary",
    "about": "about",
    "about the role": "about",
    "about the company": "about",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment": "experience",
    "skills": "skills",
    "technical skills": "skills",
    "core skills": "skills",
    "education": "education",
    "projects": "projects",
    "certifications": "certifications",
    "responsibilities": "responsibilities",
    "what you'll do": "responsibilities",
    "what you will do": "responsibilities",
    "requirements": "requirements",
    "qualifications": "requirements",
    "required qualifications": "requirements",
    "required": "requirements",
    "must have": "requirements",
    "nice to have": "preferred",
    "preferred": "preferred",
    "preferred qualifications": "preferred",
    "benefits": "benefits",
}

_MAX_CHARS = 900
_OVERLAP = 120


def chunk_document(document: Document) -> list[Chunk]:
    sections = _sections(document.text)
    job_id = document.id if document.doc_type == "job" else None
    chunks: list[Chunk] = []
    ordinal = 0
    for section, body in sections:
        for piece in _pack(body):
            chunks.append(
                Chunk(
                    id=f"{document.id}:{ordinal}",
                    document_id=document.id,
                    doc_type=document.doc_type,
                    job_id=job_id,
                    section=section,
                    ordinal=ordinal,
                    text=piece,
                    title=document.title,
                )
            )
            ordinal += 1
    if not chunks:
        chunks.append(
            Chunk(
                id=f"{document.id}:0",
                document_id=document.id,
                doc_type=document.doc_type,
                job_id=job_id,
                section="body",
                ordinal=0,
                text=document.text.strip() or document.title,
                title=document.title,
            )
        )
    return chunks


def extract_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        cleaned = line.strip().lstrip("#").strip()
        if cleaned:
            return cleaned[:140]
    return fallback[:140] or "Untitled"


def _sections(text: str) -> list[tuple[str, str]]:
    current = "body"
    buckets: list[tuple[str, list[str]]] = [(current, [])]
    skipped_title = False
    seen_content = False
    for line in text.splitlines():
        heading = _heading_name(line)
        if heading:
            current = heading
            buckets.append((current, []))
            seen_content = True
            continue
        plain = _plain_heading(line)
        if plain is not None and not skipped_title and not seen_content:
            skipped_title = True
            continue
        buckets[-1][1].append(plain if plain is not None else line)
    sections: list[tuple[str, str]] = []
    for name, lines in buckets:
        body = "\n".join(lines).strip()
        if body:
            sections.append((name, body))
    return sections or [("body", text.strip())]


def _heading_name(line: str) -> str | None:
    """Known section labels start a new chunk group. Role subheads stay inside the section."""
    stripped = line.strip()
    if not stripped:
        return None
    match = _HEADING.match(stripped)
    if match:
        if len(match.group(1)) >= 3:
            return None
        return _known_section(match.group(2))
    if len(stripped) > 60:
        return None
    if stripped.isupper() and len(stripped.split()) > 4:
        return None
    return _known_section(stripped)


def _known_section(raw: str) -> str | None:
    key = raw.strip().strip(":").lower()
    return _SECTION_ALIASES.get(key)


def _plain_heading(line: str) -> str | None:
    match = _HEADING.match(line.strip())
    if not match:
        return None
    return match.group(2).strip()


def _pack(text: str) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    if not paragraphs:
        return []
    packed: list[str] = []
    buffer = ""
    for paragraph in paragraphs:
        if not buffer:
            buffer = paragraph
            continue
        candidate = f"{buffer}\n\n{paragraph}"
        if len(candidate) <= _MAX_CHARS:
            buffer = candidate
            continue
        packed.append(buffer)
        tail = buffer[-_OVERLAP:].strip()
        buffer = f"{tail}\n\n{paragraph}".strip() if tail else paragraph
    if buffer:
        packed.append(buffer)
    return _explode(packed)


def _explode(pieces: list[str]) -> list[str]:
    output: list[str] = []
    for piece in pieces:
        if len(piece) <= _MAX_CHARS:
            output.append(piece)
            continue
        start = 0
        while start < len(piece):
            end = min(len(piece), start + _MAX_CHARS)
            if end < len(piece):
                split_at = piece.rfind(" ", start + _MAX_CHARS // 2, end)
                if split_at > start:
                    end = split_at
            output.append(piece[start:end].strip())
            if end >= len(piece):
                break
            start = max(end - _OVERLAP, start + 1)
    return [part for part in output if part]
