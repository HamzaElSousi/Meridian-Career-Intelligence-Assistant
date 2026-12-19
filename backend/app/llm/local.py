from __future__ import annotations

import re

from app.analysis.skills import Skill, find_skills, skill_in_text
from app.domain import Chunk, Document, ExperienceAlignment, JobFit
from app.retrieval.hybrid import Hit
from app.textutil import split_sentences

_JOB_REF = re.compile(r"\bjob\s*#?\s*(\d+)\b", re.IGNORECASE)
_CLAIM_PATTERNS = (
    re.compile(r"^do i have\s+(.+?)[\?\.]?$", re.IGNORECASE),
    re.compile(r"^did i work (?:at|for)\s+(.+?)[\?\.]?$", re.IGNORECASE),
    re.compile(r"^have i worked (?:at|for)\s+(.+?)[\?\.]?$", re.IGNORECASE),
    re.compile(r"^have i (?:used|done|built)\s+(.+?)[\?\.]?$", re.IGNORECASE),
    re.compile(r"^do i know\s+(.+?)[\?\.]?$", re.IGNORECASE),
)
_TOKEN_STOP = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "as",
    "at", "by", "from", "that", "this", "role", "job", "work", "worked", "working",
    "experience", "experienced", "years", "year", "have", "used", "using", "does",
    "mention", "about",
}


def detect_intent(question: str) -> str:
    text = question.lower()
    if "interview" in text or "prep question" in text:
        return "interview"
    if any(token in text for token in ("missing", "gap", "lack", "what skills", "skills am i")):
        return "gaps"
    if any(
        token in text
        for token in ("do i have", "did i work", "have i worked", "have i used", "do i know")
    ):
        return "claim"
    if any(token in text for token in ("align", "alignment", "fit", "experience")):
        return "alignment"
    return "general"


def job_id_from_question(question: str, jobs: list[Document]) -> str | None:
    match = _JOB_REF.search(question)
    if not match:
        return None
    index = int(match.group(1)) - 1
    if 0 <= index < len(jobs):
        return jobs[index].id
    return None


def compose_local(
    question: str,
    resume: Document | None,
    jobs: list[Document],
    chunks: list[Chunk],
    fits: list[JobFit],
    hits: list[Hit],
    scope_job_id: str | None,
) -> str:
    if resume is None and not jobs:
        return "Upload a resume and a job description first."
    by_id = {chunk.id: chunk for chunk in chunks}
    intent = detect_intent(question)
    scoped = [job for job in jobs if scope_job_id is None or job.id == scope_job_id]
    fit_by_id = {fit.job_id: fit for fit in fits}
    if intent == "gaps":
        return _gaps(scoped, fit_by_id, by_id, resume)
    if intent == "interview":
        return _interview(scoped, fit_by_id, chunks)
    if intent == "claim":
        return _claim(question, resume, chunks)
    if intent == "alignment":
        return _alignment(scoped, fit_by_id)
    return _general(question, hits, chunks)


def _gaps(
    jobs: list[Document],
    fits: dict[str, JobFit],
    chunks: dict[str, Chunk],
    resume: Document | None,
) -> str:
    if resume is None:
        return "Upload a resume and a job description first."
    anchor = _resume_anchor(chunks)
    lines: list[str] = []
    for job in jobs:
        fit = fits.get(job.id)
        job_anchor = _first_chunk(chunks, job.id)
        if fit is None or job_anchor is None:
            continue
        lines.append(
            f"Skills named for {job.title} that the resume does not mention [{_cite(job_anchor)}]."
        )
        if not fit.gaps:
            lines.append(
                f"No catalogued skill in {job.title} is missing from the resume [{_cite(job_anchor)}]."
            )
            continue
        for gap in fit.gaps[:8]:
            if not gap.job_chunk_id:
                continue
            lines.append(
                f"{gap.name} is named in the posting [{_cite(gap.job_chunk_id)}] "
                f"and the resume does not mention {gap.name} [{_cite(anchor)}]."
            )
    return "\n".join(lines) if lines else "Upload a resume and a job description first."


def _interview(
    jobs: list[Document],
    fits: dict[str, JobFit],
    chunks: list[Chunk],
) -> str:
    by_id = {chunk.id: chunk for chunk in chunks}
    lines: list[str] = []
    for job in jobs:
        fit = fits.get(job.id)
        anchor = _first_chunk(by_id, job.id)
        if fit is None or anchor is None:
            continue
        lines.append(
            "Interview preparation for "
            f"{job.title}, drawn only from the posting and the resume [{_cite(anchor)}]."
        )
        gaps = [gap for gap in fit.gaps if gap.job_chunk_id][:3]
        if not gaps:
            lines.append(
                "The catalogued requirements already appear in the resume, "
                f"so prepare to walk through a specific project [{_cite(anchor)}]."
            )
        for index, gap in enumerate(gaps, start=1):
            lines.append(
                f"{index}. The posting requires {gap.name}, which the resume does not mention "
                f"[{_cite(gap.job_chunk_id or anchor.id)}]."
            )
        job_chunks = [chunk for chunk in chunks if chunk.document_id == job.id]
        for sentence, chunk in _responsibility_sentences(job_chunks)[:2]:
            safe = _one_line(sentence)
            lines.append(
                f'Be ready to speak to this responsibility from the posting: "{safe}" [{_cite(chunk)}].'
            )
    return "\n".join(lines) if lines else "Upload a resume and a job description first."


def _claim(question: str, resume: Document | None, chunks: list[Chunk]) -> str:
    if resume is None:
        return "Upload a resume and a job description first."
    by_id = {chunk.id: chunk for chunk in chunks}
    anchor = _resume_anchor(by_id)
    subject = _claim_subject(question)
    skills = find_skills(subject)
    consumed = {token for skill in skills for token in _skill_tokens(skill)}
    missing: list[str] = []
    found: list[tuple[str, Chunk, str]] = []
    for skill in skills:
        if skill_in_text(skill, resume.text):
            chunk = _chunk_with_skill(chunks, skill, "resume")
            if chunk is not None:
                found.append((skill.name, chunk, _excerpt_for(chunk.text, skill.name)))
        else:
            missing.append(skill.name)
    for token in _significant_tokens(subject):
        if token in consumed:
            continue
        surface = _surface(subject, token)
        if token in resume.text.lower():
            chunk = _chunk_with_phrase(chunks, token, "resume")
            if chunk is not None:
                found.append((surface, chunk, _excerpt_for(chunk.text, token)))
        else:
            missing.append(surface)
    if missing:
        listed = ", ".join(missing)
        return (
            f"That claim is not supported. The resume does not mention {listed} [{_cite(anchor)}]."
        )
    lines: list[str] = []
    for label, chunk, excerpt in found:
        if len(excerpt) >= 12:
            lines.append(f'The resume mentions {label}: "{_one_line(excerpt)}" [{_cite(chunk)}].')
        else:
            lines.append(f"The resume mentions {label} [{_cite(chunk)}].")
    if not lines:
        return f"The resume does not mention {subject} [{_cite(anchor)}]."
    return "\n".join(lines)


def _alignment(jobs: list[Document], fits: dict[str, JobFit]) -> str:
    lines: list[str] = []
    for job in jobs:
        fit = fits.get(job.id)
        if fit is None or fit.experience is None:
            continue
        lines.extend(_alignment_lines(job.title, fit.experience))
    return "\n".join(lines) if lines else "Upload a resume and a job description first."


def _alignment_lines(title: str, experience: ExperienceAlignment) -> list[str]:
    resume_quote = _one_line(experience.resume_excerpt)
    job_quote = _one_line(experience.job_excerpt)
    lines = [
        f"Comparison against {title} uses the passages that follow [{_cite(experience.job_chunk_id)}].",
        f'Closest resume passage: "{resume_quote}" [{_cite(experience.resume_chunk_id)}].',
        f'Closest posting passage: "{job_quote}" [{_cite(experience.job_chunk_id)}].',
    ]
    terms = [
        term
        for term in experience.shared_terms
        if term in resume_quote.lower() and term in job_quote.lower()
    ]
    if terms:
        shown = ", ".join(terms[:5])
        lines.append(
            f"Shared wording in those passages includes {shown} "
            f"[{_cite(experience.resume_chunk_id)}] [{_cite(experience.job_chunk_id)}]."
        )
    return lines


def _general(question: str, hits: list[Hit], chunks: list[Chunk]) -> str:
    selected = _select_for_question(question, hits, chunks)
    if not selected:
        return "Upload a resume and a job description first."
    lines = [f"Retrieved passages from the uploaded documents follow [{_cite(selected[0])}]."]
    for chunk in selected[:3]:
        excerpt = _one_line(_first_long_sentence(chunk.text))
        lines.append(f'{chunk.title}, {chunk.section}: "{excerpt}" [{_cite(chunk)}].')
    return "\n".join(lines)


def _select_for_question(question: str, hits: list[Hit], chunks: list[Chunk]) -> list[Chunk]:
    prefer_resume = "resume" in question.lower()
    pinned: list[Chunk] = []
    for skill in find_skills(question):
        matches = [chunk for chunk in chunks if skill_in_text(skill, chunk.text)]
        if prefer_resume:
            matches.sort(key=lambda chunk: 0 if chunk.doc_type == "resume" else 1)
        pinned.extend(matches[:2])
    ordered = pinned + [hit.chunk for hit in hits]
    seen: set[str] = set()
    selected: list[Chunk] = []
    for chunk in ordered:
        if chunk.id in seen:
            continue
        seen.add(chunk.id)
        selected.append(chunk)
    return selected


def _responsibility_sentences(chunks: list[Chunk]) -> list[tuple[str, Chunk]]:
    pairs: list[tuple[str, Chunk]] = []
    priority = {"responsibilities": 0, "requirements": 1, "about": 2}
    ordered = sorted(chunks, key=lambda chunk: (priority.get(chunk.section, 9), chunk.ordinal))
    for chunk in ordered:
        if chunk.section not in priority:
            continue
        for sentence in split_sentences(chunk.text):
            if len(sentence) >= 40:
                pairs.append((sentence, chunk))
    return pairs


def _claim_subject(question: str) -> str:
    cleaned = " ".join(question.strip().split())
    for pattern in _CLAIM_PATTERNS:
        match = pattern.match(cleaned)
        if match:
            return match.group(1).strip().strip("\"'")
    return cleaned.strip().rstrip("?").strip()


def _significant_tokens(subject: str) -> list[str]:
    tokens: list[str] = []
    for raw in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", subject.lower()):
        if len(raw) < 4 or raw in _TOKEN_STOP:
            continue
        tokens.append(raw)
    return tokens


def _skill_tokens(skill: Skill) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", skill.name.lower()) if len(word) >= 4}


def _surface(subject: str, token: str) -> str:
    match = re.search(rf"\b{re.escape(token)}\b", subject, re.IGNORECASE)
    return match.group(0) if match else token


def _chunk_with_skill(chunks: list[Chunk], skill: Skill, doc_type: str) -> Chunk | None:
    holders = [chunk for chunk in chunks if chunk.doc_type == doc_type and skill_in_text(skill, chunk.text)]
    holders.sort(key=lambda chunk: (0 if chunk.section == "skills" else 1, chunk.ordinal))
    return holders[0] if holders else None


def _chunk_with_phrase(chunks: list[Chunk], phrase: str, doc_type: str) -> Chunk | None:
    needle = phrase.lower()
    for chunk in chunks:
        if chunk.doc_type == doc_type and needle in chunk.text.lower():
            return chunk
    return None


def _excerpt_for(text: str, needle: str) -> str:
    for sentence in split_sentences(text):
        if needle.lower() in sentence.lower() and len(sentence) >= 12:
            return sentence
    lowered = text.lower()
    index = lowered.find(needle.lower())
    if index < 0:
        return ""
    start = max(0, index - 40)
    end = min(len(text), index + len(needle) + 80)
    return text[start:end].strip()


def _first_long_sentence(text: str) -> str:
    for sentence in split_sentences(text):
        if len(sentence) >= 40:
            return sentence
    return text.strip()[:280]


def _resume_anchor(chunks: dict[str, Chunk]) -> Chunk:
    resume_chunks = [chunk for chunk in chunks.values() if chunk.doc_type == "resume"]
    skills = [chunk for chunk in resume_chunks if chunk.section == "skills"]
    if skills:
        return skills[0]
    if resume_chunks:
        return sorted(resume_chunks, key=lambda chunk: chunk.ordinal)[0]
    raise LookupError("No resume chunk is available.")


def _first_chunk(chunks: dict[str, Chunk], document_id: str) -> Chunk | None:
    owned = [chunk for chunk in chunks.values() if chunk.document_id == document_id]
    if not owned:
        return None
    return sorted(owned, key=lambda chunk: chunk.ordinal)[0]


def _cite(chunk_or_id: Chunk | str) -> str:
    chunk_id = chunk_or_id.id if isinstance(chunk_or_id, Chunk) else chunk_or_id
    return f"c:{chunk_id}"


def _one_line(text: str) -> str:
    return " ".join(text.replace('"', "'").split())
