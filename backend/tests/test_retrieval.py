from __future__ import annotations

from app.domain import Chunk
from app.retrieval.hybrid import HybridIndex


def _chunk(chunk_id: str, text: str, doc_type: str = "job", section: str = "requirements") -> Chunk:
    return Chunk(
        id=chunk_id,
        document_id=chunk_id.split(":")[0],
        doc_type=doc_type,
        job_id=None if doc_type == "resume" else chunk_id.split(":")[0],
        section=section,
        ordinal=0,
        text=text,
        title="Doc",
    )


def test_bm25_ranks_the_exact_skill_first() -> None:
    index = HybridIndex()
    index.rebuild(
        [
            _chunk("a:0", "We keep a Kubernetes cluster and Terraform modules for every environment."),
            _chunk("b:0", "The team writes Python services and reviews pull requests on Fridays."),
            _chunk("c:0", "Office snacks include fruit and coffee."),
        ]
    )
    hits = index.search("Kubernetes", k=3)
    assert hits[0].chunk.id == "a:0"
    assert hits[0].bm25 > hits[1].bm25


def test_filter_keeps_resume_and_one_job() -> None:
    index = HybridIndex()
    index.rebuild(
        [
            _chunk("resume:0", "Python and FastAPI", doc_type="resume", section="skills"),
            _chunk("helios:0", "FHIR interfaces and Python"),
            _chunk("lumen:0", "HIPAA and React"),
        ]
    )
    hits = index.search(
        "FHIR",
        k=5,
        predicate=lambda chunk: chunk.doc_type == "resume" or chunk.job_id == "helios",
    )
    ids = {hit.chunk.id for hit in hits}
    assert "lumen:0" not in ids
    assert hits[0].chunk.id == "helios:0"
    assert hits[0].vector >= 0
