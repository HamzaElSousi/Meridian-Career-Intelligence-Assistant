from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from app.analysis.skills import find_skills
from app.ingestion.parse import ParseError

router = APIRouter()


class JobTextIn(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)
    title: str | None = None


class ChatIn(BaseModel):
    question: str = Field(min_length=2, max_length=2_000)
    job_id: str | None = None


def _workspace(request: Request):
    return request.app.state.workspace


@router.get("/health")
def health(request: Request) -> dict[str, object]:
    workspace = _workspace(request)
    provider = workspace.provider
    return {
        "status": "ok",
        "provider": provider.name,
        "model": provider.model or None,
        "documents": workspace.store.document_count(),
        "chunks": len(workspace.store.list_chunks()),
    }


@router.get("/metrics")
def metrics(request: Request) -> dict[str, object]:
    return _workspace(request).metrics.snapshot()


@router.get("/api/workspace")
def get_workspace(request: Request) -> dict[str, object]:
    workspace = _workspace(request)
    resume = workspace.store.get_resume()
    documents = [
        {
            "id": doc.id,
            "doc_type": doc.doc_type,
            "title": doc.title,
            "filename": doc.filename,
            "created_at": doc.created_at,
            "preview": _preview(doc.text),
        }
        for doc in workspace.store.list_documents()
    ]
    provider = workspace.provider
    return {
        "provider": {"name": provider.name, "model": provider.model or None},
        "documents": documents,
        "resume_skills": [] if resume is None else [skill.name for skill in find_skills(resume.text)],
        "matrix": workspace.matrix(),
        "chunk_count": len(workspace.store.list_chunks()),
    }


@router.post("/api/resume")
async def upload_resume(request: Request, file: UploadFile = File(...)) -> dict[str, object]:
    data = await file.read()
    return _add(request, "resume", file.filename or "resume.txt", data, None)


@router.post("/api/jobs")
async def upload_job(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
) -> dict[str, object]:
    data = await file.read()
    return _add(request, "job", file.filename or "job.txt", data, title)


@router.post("/api/jobs/text")
def paste_job(request: Request, body: JobTextIn) -> dict[str, object]:
    return _add(request, "job", "pasted-job.md", body.text.encode("utf-8"), body.title)


@router.delete("/api/documents/{document_id}")
def delete_document(request: Request, document_id: str) -> dict[str, bool]:
    if not _workspace(request).delete(document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True}


@router.post("/api/workspace/sample")
def reload_sample(request: Request) -> dict[str, object]:
    _workspace(request).load_samples()
    return get_workspace(request)


@router.post("/api/chat")
def chat(request: Request, body: ChatIn) -> dict[str, object]:
    try:
        return _workspace(request).chat(body.question, body.job_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="That job is not in the workspace.") from None


@router.get("/api/chunks/{chunk_id:path}")
def get_chunk(request: Request, chunk_id: str) -> dict[str, object]:
    chunk = _workspace(request).store.get_chunk(chunk_id)
    if chunk is None:
        raise HTTPException(status_code=404, detail="Passage not found.")
    return asdict(chunk)


_SECTION_LABELS = {
    "summary",
    "professional summary",
    "skills",
    "technical skills",
    "experience",
    "work experience",
    "professional experience",
    "education",
    "projects",
    "about",
    "responsibilities",
    "requirements",
    "preferred",
    "benefits",
    "certifications",
}


def _preview(text: str) -> str:
    """Library blurb: prose only, not the title or a bare section label, cut on a word."""
    lines: list[str] = []
    skipped_title = False
    for raw in text.splitlines():
        cleaned = raw.strip().lstrip("#").strip()
        if not cleaned:
            continue
        if not skipped_title:
            skipped_title = True
            continue
        if cleaned.lower().strip(":") in _SECTION_LABELS:
            continue
        lines.append(cleaned)
    blob = " ".join(" ".join(lines).split())
    limit = 420
    if len(blob) <= limit:
        return blob
    window = blob[:limit]
    # ". " is a sentence boundary. A bare "." also appears inside "Node.js".
    sentence_end = window.rfind(". ")
    if sentence_end >= 80:
        return window[: sentence_end + 1].strip()
    space = window.rfind(" ")
    if space > 80:
        return window[:space].rstrip(".,;:") + "…"
    return window.rstrip() + "…"


def _add(
    request: Request, doc_type: str, filename: str, data: bytes, title: str | None
) -> dict[str, object]:
    try:
        document = _workspace(request).add_upload(doc_type, filename, data, title)
    except ParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "id": document.id,
        "doc_type": document.doc_type,
        "title": document.title,
        "filename": document.filename,
    }
