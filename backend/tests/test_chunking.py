from __future__ import annotations

from app.domain import Document
from app.ingestion.chunking import chunk_document


def _document(text: str, doc_type: str = "resume", doc_id: str = "doc") -> Document:
    return Document(
        id=doc_id,
        doc_type=doc_type,
        title="Sample",
        filename="sample.md",
        text=text,
        created_at="2024-01-01T00:00:00+00:00",
    )


def test_known_headings_become_sections_and_subheads_stay_inside() -> None:
    text = """
# Alex Rivera

## Experience

### Independent engineer, Brightwork Studio

Designed and shipped a retrieval-augmented scheduling assistant for an outpatient clinic pilot.

## Skills

Python and FastAPI.
""".strip()
    chunks = chunk_document(_document(text))
    sections = {chunk.section for chunk in chunks}
    assert "experience" in sections
    assert "skills" in sections
    experience = " ".join(chunk.text for chunk in chunks if chunk.section == "experience")
    assert "Brightwork Studio" in experience
    assert "independent-engineer" not in sections
    assert all(chunk.doc_type == "resume" and chunk.job_id is None for chunk in chunks)
    assert chunks[0].id == "doc:0"


def test_job_chunks_carry_job_id_and_do_not_cross_sections() -> None:
    text = """
# Northwind Analytics - Backend Platform Engineer

## Requirements

Kafka for event streams. Redis for short-lived job state.

## Benefits

Remote-first work and a learning credit.
""".strip()
    chunks = chunk_document(_document(text, "job", "job1"))
    by_section = {chunk.section: chunk.text for chunk in chunks}
    assert "Kafka" in by_section["requirements"]
    assert "Kafka" not in by_section["benefits"]
    assert all(chunk.job_id == "job1" for chunk in chunks)


def test_long_section_is_split_with_a_size_cap() -> None:
    paragraph = " ".join(["PostgreSQL schema design"] * 200)
    text = f"# Role\n\n## Requirements\n\n{paragraph}\n"
    chunks = chunk_document(_document(text, "job", "long"))
    requirements = [chunk for chunk in chunks if chunk.section == "requirements"]
    assert len(requirements) > 1
    assert all(len(chunk.text) <= 900 for chunk in requirements)
