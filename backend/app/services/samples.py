from __future__ import annotations

from pathlib import Path

from app.domain import Document
from app.ingestion.chunking import extract_title

_SAMPLE_ROOT = Path(__file__).resolve().parents[1] / "samples"

_FILES = (
    ("sample-resume", "resume", "alex-rivera-resume.md", "resume.md", "2024-06-01T00:00:00+00:00"),
    (
        "sample-job-helios",
        "job",
        "helios-forward-deployed-engineer.md",
        "jobs/helios.md",
        "2024-06-01T00:00:01+00:00",
    ),
    (
        "sample-job-northwind",
        "job",
        "northwind-backend-platform.md",
        "jobs/northwind.md",
        "2024-06-01T00:00:02+00:00",
    ),
    (
        "sample-job-lumen",
        "job",
        "lumen-clinical-trials.md",
        "jobs/lumen.md",
        "2024-06-01T00:00:03+00:00",
    ),
)


def sample_documents() -> list[Document]:
    documents: list[Document] = []
    for doc_id, doc_type, filename, relative, created_at in _FILES:
        text = (_SAMPLE_ROOT / relative).read_text(encoding="utf-8").strip()
        documents.append(
            Document(
                id=doc_id,
                doc_type=doc_type,
                title=extract_title(text, filename),
                filename=filename,
                text=text,
                created_at=created_at,
            )
        )
    return documents
