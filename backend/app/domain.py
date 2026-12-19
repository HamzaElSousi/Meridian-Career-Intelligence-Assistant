from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Document:
    id: str
    doc_type: str
    title: str
    filename: str
    text: str
    created_at: str


@dataclass
class Chunk:
    id: str
    document_id: str
    doc_type: str
    job_id: str | None
    section: str
    ordinal: int
    text: str
    title: str


@dataclass
class SkillEvidence:
    name: str
    section: str | None
    resume_chunk_id: str | None
    resume_excerpt: str | None
    job_chunk_id: str | None
    job_excerpt: str | None


@dataclass
class ExperienceAlignment:
    shared_terms: list[str]
    resume_excerpt: str
    resume_chunk_id: str
    job_excerpt: str
    job_chunk_id: str
    score: float


@dataclass
class JobFit:
    job_id: str
    title: str
    filename: str
    overall: int
    skill_coverage: float
    experience_alignment: float
    matched: list[SkillEvidence] = field(default_factory=list)
    gaps: list[SkillEvidence] = field(default_factory=list)
    extras: list[str] = field(default_factory=list)
    experience: ExperienceAlignment | None = None
