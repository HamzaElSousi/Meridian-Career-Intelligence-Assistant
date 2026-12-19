from __future__ import annotations

from app.analysis.skills import Skill, find_skills, first_match_span, skill_in_text
from app.domain import Chunk, ExperienceAlignment, JobFit, SkillEvidence
from app.retrieval.tokenize import tokenize
from app.textutil import split_sentences

JOB_SKILL_SECTIONS = {
    "requirements",
    "preferred",
    "responsibilities",
    "about",
    "qualifications",
    "body",
    "summary",
}
RESUME_SECTION_PRIORITY = ("skills", "experience", "projects", "summary", "education", "body")
JOB_SECTION_PRIORITY = ("requirements", "preferred", "responsibilities", "about", "body")
EXPERIENCE_SECTIONS = {"experience", "projects", "summary"}
RESPONSIBILITY_SECTIONS = {"responsibilities", "requirements", "about"}


def analyze_jobs(
    resume_chunks: list[Chunk],
    jobs: list[tuple[str, str, str, list[Chunk]]],
) -> list[JobFit]:
    """jobs entries are (job_id, title, filename, chunks). Scores are overlap, not a model."""
    resume_text = "\n".join(chunk.text for chunk in resume_chunks)
    resume_skills = {skill.name: skill for skill in find_skills(resume_text)}
    fits: list[JobFit] = []
    for job_id, title, filename, chunks in jobs:
        job_skill_chunks = [chunk for chunk in chunks if chunk.section in JOB_SKILL_SECTIONS]
        job_text = "\n".join(chunk.text for chunk in job_skill_chunks) or "\n".join(
            chunk.text for chunk in chunks
        )
        job_skills = {skill.name: skill for skill in find_skills(job_text)}
        matched_names = [name for name in job_skills if name in resume_skills]
        gap_names = [name for name in job_skills if name not in resume_skills]
        extra_names = [name for name in resume_skills if name not in job_skills]
        matched = [
            _evidence(name, job_skills[name], resume_chunks, job_skill_chunks) for name in matched_names
        ]
        gaps = [
            _evidence(name, job_skills[name], resume_chunks, job_skill_chunks, gap=True)
            for name in gap_names
        ]
        experience = _experience(resume_chunks, chunks)
        coverage = (len(matched_names) / len(job_skills)) if job_skills else experience.score
        overall = round(100 * (0.8 * coverage + 0.2 * experience.score))
        fits.append(
            JobFit(
                job_id=job_id,
                title=title,
                filename=filename,
                overall=max(0, min(100, overall)),
                skill_coverage=round(coverage, 4),
                experience_alignment=round(experience.score, 4),
                matched=matched,
                gaps=gaps,
                extras=extra_names[:8],
                experience=experience,
            )
        )
    return fits


def _evidence(
    name: str,
    skill: Skill,
    resume_chunks: list[Chunk],
    job_chunks: list[Chunk],
    gap: bool = False,
) -> SkillEvidence:
    job_chunk = _best_chunk(job_chunks, skill, JOB_SECTION_PRIORITY)
    resume_chunk = None if gap else _best_chunk(resume_chunks, skill, RESUME_SECTION_PRIORITY)
    return SkillEvidence(
        name=name,
        section=job_chunk.section if job_chunk else None,
        resume_chunk_id=None if resume_chunk is None else resume_chunk.id,
        resume_excerpt=None if resume_chunk is None else _excerpt(resume_chunk.text, skill),
        job_chunk_id=None if job_chunk is None else job_chunk.id,
        job_excerpt=None if job_chunk is None else _excerpt(job_chunk.text, skill),
    )


def _best_chunk(chunks: list[Chunk], skill: Skill, priority: tuple[str, ...]) -> Chunk | None:
    holders = [chunk for chunk in chunks if skill_in_text(skill, chunk.text)]
    if not holders:
        return None
    rank = {name: index for index, name in enumerate(priority)}
    holders.sort(key=lambda chunk: (rank.get(chunk.section, len(priority)), chunk.ordinal))
    return holders[0]


def _excerpt(text: str, skill: Skill) -> str:
    span = first_match_span(skill, text)
    if span is None:
        return _trim_sentence(text[:320])
    start, end = span
    left = max(text.rfind(".", 0, start), text.rfind("\n", 0, start))
    left = 0 if left < 0 else left + 1
    right_period = text.find(".", end)
    right_break = text.find("\n", end)
    candidates = [pos for pos in (right_period, right_break) if pos >= 0]
    right = min(candidates) + 1 if candidates else len(text)
    snippet = text[left:right].strip()
    if len(snippet) > 320:
        window_start = max(0, start - 80)
        window_end = min(len(text), end + 180)
        snippet = text[window_start:window_end].strip()
    return snippet


def _trim_sentence(text: str) -> str:
    stripped = text.strip()
    return stripped[:320]


def _experience(resume_chunks: list[Chunk], job_chunks: list[Chunk]) -> ExperienceAlignment:
    resume_pool = [chunk for chunk in resume_chunks if chunk.section in EXPERIENCE_SECTIONS] or resume_chunks
    job_pool = [chunk for chunk in job_chunks if chunk.section in RESPONSIBILITY_SECTIONS] or job_chunks
    resume_text = "\n".join(chunk.text for chunk in resume_pool)
    job_text = "\n".join(chunk.text for chunk in job_pool)
    score = _alignment_score(resume_text, job_text)
    pair = _best_pair(resume_pool, job_pool)
    if pair is None:
        resume_chunk = resume_pool[0]
        job_chunk = job_pool[0]
        resume_sentence = _trim_sentence(resume_chunk.text)
        job_sentence = _trim_sentence(job_chunk.text)
    else:
        resume_sentence, resume_chunk, job_sentence, job_chunk = pair
    shared = _shared_terms(resume_sentence, job_sentence)
    return ExperienceAlignment(
        shared_terms=shared,
        resume_excerpt=resume_sentence,
        resume_chunk_id=resume_chunk.id,
        job_excerpt=job_sentence,
        job_chunk_id=job_chunk.id,
        score=score,
    )


def _alignment_score(resume_text: str, job_text: str) -> float:
    resume_terms = set(tokenize(resume_text))
    job_terms = set(tokenize(job_text))
    if not resume_terms or not job_terms:
        return 0.0
    overlap = len(resume_terms & job_terms)
    # 26 shared content words is a full mark. The cap keeps a long posting
    # that reuses ordinary engineering vocabulary from reading as a perfect match.
    return min(1.0, overlap / 26.0)


def _best_pair(
    resume_chunks: list[Chunk], job_chunks: list[Chunk]
) -> tuple[str, Chunk, str, Chunk] | None:
    best: tuple[tuple[int, int, float], str, Chunk, str, Chunk] | None = None
    for resume_chunk in resume_chunks:
        for resume_sentence in _candidate_sentences(resume_chunk.text):
            for job_chunk in job_chunks:
                for job_sentence in _candidate_sentences(job_chunk.text):
                    rank = _pair_rank(resume_sentence, job_sentence)
                    if best is None or rank > best[0]:
                        best = (rank, resume_sentence, resume_chunk, job_sentence, job_chunk)
    if best is None:
        return None
    return best[1], best[2], best[3], best[4]


def _candidate_sentences(text: str) -> list[str]:
    sentences = [sentence for sentence in split_sentences(text) if len(sentence) >= 40]
    return sentences or ([text.strip()[:320]] if text.strip() else [])


def _pair_rank(left: str, right: str) -> tuple[int, int, float]:
    a = set(tokenize(left))
    b = set(tokenize(right))
    if not a or not b:
        return (0, 0, 0.0)
    overlap = len(a & b)
    richness = min(len(left), len(right))
    jaccard = overlap / len(a | b)
    return (overlap, richness, jaccard)


def _shared_terms(left: str, right: str) -> list[str]:
    shared = set(tokenize(left)) & set(tokenize(right))
    ranked = sorted(shared, key=lambda term: (-len(term), term))
    return ranked[:6]


