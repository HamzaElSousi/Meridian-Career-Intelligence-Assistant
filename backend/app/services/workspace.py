from __future__ import annotations

import logging
import re
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.analysis.fit import analyze_jobs
from app.analysis.skills import find_skills, skill_in_text
from app.config import Settings
from app.domain import Chunk, Document
from app.guardrails.grounding import verify
from app.ingestion.chunking import chunk_document, extract_title
from app.ingestion.parse import ParseError, parse_bytes
from app.llm.local import compose_local, detect_intent, job_id_from_question
from app.llm.providers import ProviderError, build_provider
from app.logging_config import request_id_ctx
from app.observability.metrics import Metrics
from app.retrieval.hybrid import Hit, HybridIndex
from app.store.db import Store

logger = logging.getLogger("meridian")

_SYSTEM_PROMPT = (
    "You are Meridian, a careful career analyst. Use only the source passages. "
    "Every sentence that states a fact must end with a citation copied from the source "
    "labels, in the form [c:ID]. Never invent employers, dates, skills, or responsibilities. "
    "If the sources do not support a claim, say it is not supported and cite the passage "
    "you checked. Do not say the resume mentions a skill unless a resume passage contains it. "
    "Do not use outside knowledge about the candidate."
)


class Workspace:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = Store(settings.resolved_data_dir() / "meridian.db")
        self.index = HybridIndex()
        self.metrics = Metrics()
        self.provider = build_provider(settings)
        self.reload()

    def reload(self) -> None:
        self.index.rebuild(self.store.list_chunks())

    def ensure_seed(self) -> None:
        if self.store.document_count() == 0:
            self.load_samples()

    def load_samples(self) -> None:
        from app.services.samples import sample_documents

        self.store.clear()
        for document in sample_documents():
            chunks = chunk_document(document)
            self.store.insert(document, chunks)
        self.reload()
        logger.info(
            "sample workspace loaded",
            extra={"event_data": {"documents": self.store.document_count()}},
        )

    def add_upload(self, doc_type: str, filename: str, data: bytes, title: str | None = None) -> Document:
        if len(data) > self.settings.max_upload_bytes:
            raise ParseError("File is larger than 5 MB.")
        safe_name = Path(filename or "upload.txt").name or "upload.txt"
        try:
            text = parse_bytes(safe_name, data)
        except ParseError:
            raise
        except Exception as exc:
            raise ParseError("That file could not be read.") from exc
        return self.add_text(doc_type, safe_name, text, title)

    def add_text(self, doc_type: str, filename: str, text: str, title: str | None = None) -> Document:
        cleaned = text.replace("\x00", "").strip()
        if not cleaned:
            raise ParseError("No text found in that file.")
        if len(cleaned) > 200_000:
            raise ParseError("That document is too long to index here.")
        if doc_type == "resume":
            self.store.delete_resumes()
        document = Document(
            id=uuid4().hex[:12],
            doc_type=doc_type,
            title=(title or "").strip() or extract_title(cleaned, filename),
            filename=filename,
            text=cleaned,
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        self.store.insert(document, chunk_document(document))
        self.reload()
        return document

    def delete(self, document_id: str) -> bool:
        deleted = self.store.delete(document_id)
        if deleted:
            self.reload()
        return deleted

    def matrix(self) -> list[dict[str, object]]:
        resume = self.store.get_resume()
        jobs = self.store.list_jobs()
        if resume is None:
            return []
        packed = [
            (job.id, job.title, job.filename, self.store.chunks_for(job.id)) for job in jobs
        ]
        return [asdict(fit) for fit in analyze_jobs(self.store.chunks_for(resume.id), packed)]

    def chat(self, question: str, job_id: str | None) -> dict[str, object]:
        started = time.perf_counter()
        question = question.strip()
        resume = self.store.get_resume()
        jobs = self.store.list_jobs()
        chunks = self.store.list_chunks()
        if job_id == "":
            job_id = None
        if job_id is None:
            job_id = job_id_from_question(question, jobs)
        if job_id is not None and all(job.id != job_id for job in jobs):
            raise KeyError(job_id)

        scoped_jobs = [job for job in jobs if job_id is None or job.id == job_id]
        retrieval_started = time.perf_counter()
        hits, prompt_hits = self._retrieve(question, chunks, job_id, scoped_jobs)
        retrieval_ms = (time.perf_counter() - retrieval_started) * 1000
        fits = []
        if resume is not None and jobs:
            fits = analyze_jobs(
                self.store.chunks_for(resume.id),
                [(job.id, job.title, job.filename, self.store.chunks_for(job.id)) for job in jobs],
            )
        intent = detect_intent(question)
        local_text = compose_local(question, resume, jobs, chunks, fits, hits, job_id)
        resume_text = resume.text if resume else ""
        answer, provider_name, model, warning, llm_ms, prompt_tokens, completion_tokens = self._speak(
            question, prompt_hits, local_text, resume_text
        )
        by_id = {chunk.id: chunk for chunk in chunks}
        report = verify(answer, by_id, resume_text)
        if not report.passed and answer.strip() != local_text.strip():
            answer = local_text
            provider_name = "local"
            warning = (
                "The model draft failed grounding checks and was replaced with an extractive answer."
            )
            report = verify(answer, by_id, resume_text)
        if report.passed:
            self.metrics.grounding_passes += 1
        else:
            self.metrics.grounding_failures += 1
        total_ms = (time.perf_counter() - started) * 1000
        retrieval_payload = [_hit_payload(hit) for hit in hits]
        cited = _citations_in_order(answer, by_id)
        self.metrics.chat_requests += 1
        self.metrics.retrieval_calls += 1
        self.metrics.retrieval_ms_total += retrieval_ms
        if llm_ms or prompt_tokens or completion_tokens:
            self.metrics.llm_calls += 1
            self.metrics.llm_ms_total += llm_ms
            self.metrics.prompt_tokens += prompt_tokens
            self.metrics.completion_tokens += completion_tokens
        self.metrics.last_request_id = request_id_ctx.get()
        self.metrics.last_provider = provider_name
        self.metrics.last_intent = intent
        self.metrics.last_grounding_passed = report.passed
        self.metrics.last_retrieval = retrieval_payload
        logger.info(
            "chat",
            extra={
                "event_data": {
                    "intent": intent,
                    "provider": provider_name,
                    "retrieval_ms": round(retrieval_ms, 2),
                    "llm_ms": round(llm_ms, 2),
                    "grounded": report.passed,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "scope_job_id": job_id,
                }
            },
        )
        return {
            "answer": answer,
            "warning": warning,
            "provider": provider_name,
            "model": model or None,
            "intent": intent,
            "scope_job_id": job_id,
            "grounding": {
                "passed": report.passed,
                "issues": [asdict(issue) for issue in report.issues],
            },
            "citations": cited,
            "retrieval": retrieval_payload,
            "timing": {
                "retrieval_ms": round(retrieval_ms, 2),
                "llm_ms": round(llm_ms, 2),
                "total_ms": round(total_ms, 2),
            },
        }

    def _speak(
        self, question: str, hits: list[Hit], local_text: str, resume_text: str
    ) -> tuple[str, str, str, str | None, float, int, int]:
        if self.provider.name == "local" or not hits:
            return local_text, "local", "", None, 0.0, 0, 0
        system, user = _prompt(question, [hit.chunk for hit in hits])
        started = time.perf_counter()
        try:
            completion = self.provider.complete(system, user)
        except ProviderError as exc:
            self.metrics.provider_errors += 1
            logger.warning("llm provider failed", extra={"event_data": {"error": str(exc)}})
            warning = f"The LLM provider was unavailable ({exc}). Answered from the documents directly."
            return local_text, "local", "", warning, 0.0, 0, 0
        llm_ms = (time.perf_counter() - started) * 1000
        allowed = {hit.chunk.id: hit.chunk for hit in hits}
        draft_report = verify(completion.text, allowed, resume_text)
        if draft_report.passed:
            return (
                completion.text.strip(),
                self.provider.name,
                completion.model,
                None,
                llm_ms,
                completion.prompt_tokens,
                completion.completion_tokens,
            )
        warning = "The model draft failed grounding checks and was replaced with an extractive answer."
        return (
            local_text,
            "local",
            completion.model,
            warning,
            llm_ms,
            completion.prompt_tokens,
            completion.completion_tokens,
        )

    def _retrieve(
        self,
        question: str,
        chunks: list[Chunk],
        job_id: str | None,
        scoped_jobs: list[Document],
    ) -> tuple[list[Hit], list[Hit]]:
        titles = " ".join(job.title for job in scoped_jobs)
        expanded = f"{question} {titles}".strip()
        intent = detect_intent(question)
        if intent in {"gaps", "interview"}:
            expanded += " requirements qualifications skills"
        elif intent == "alignment":
            expanded += " experience responsibilities"

        def predicate(chunk: Chunk) -> bool:
            if chunk.doc_type == "resume":
                return True
            if job_id is None:
                return chunk.doc_type == "job"
            return chunk.job_id == job_id

        hits = self.index.search(expanded, k=8, predicate=predicate)
        return hits, _pin_hits(question, chunks, hits, predicate)


def _pin_hits(question: str, chunks: list[Chunk], hits: list[Hit], predicate) -> list[Hit]:
    """Keep requirement and skill passages in context even when BM25 ranks them lower."""
    pinned: list[Chunk] = []
    for skill in find_skills(question):
        for chunk in chunks:
            if predicate(chunk) and skill_in_text(skill, chunk.text):
                pinned.append(chunk)
                break
    for chunk in chunks:
        if predicate(chunk) and chunk.section in {"requirements", "skills"}:
            pinned.append(chunk)
    deduped: list[Hit] = []
    seen: set[str] = set()
    for chunk in pinned:
        if chunk.id in seen:
            continue
        seen.add(chunk.id)
        deduped.append(Hit(chunk=chunk, score=1.0, bm25=0.0, vector=0.0))
    for hit in hits:
        if hit.chunk.id in seen:
            continue
        seen.add(hit.chunk.id)
        deduped.append(hit)
    return deduped[:10]


def _prompt(question: str, chunks: list[Chunk]) -> tuple[str, str]:
    blocks = []
    for chunk in chunks:
        text = chunk.text if len(chunk.text) <= 1200 else chunk.text[:1200]
        blocks.append(
            f"[c:{chunk.id}] doc_type={chunk.doc_type} section={chunk.section} title={chunk.title}\n{text}"
        )
    user = "Sources:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"
    return _SYSTEM_PROMPT, user


def _hit_payload(hit: Hit) -> dict[str, object]:
    preview = " ".join(hit.chunk.text.split())[:220]
    return {
        "id": hit.chunk.id,
        "score": hit.score,
        "bm25": hit.bm25,
        "vector": hit.vector,
        "section": hit.chunk.section,
        "doc_type": hit.chunk.doc_type,
        "title": hit.chunk.title,
        "preview": preview,
    }


def _citations_in_order(answer: str, chunks: dict[str, Chunk]) -> list[dict[str, object]]:
    ordered: list[dict[str, object]] = []
    seen: set[str] = set()
    for match in re.finditer(r"\[c:([^\]]+)\]", answer):
        chunk_id = match.group(1)
        if chunk_id in seen or chunk_id not in chunks:
            continue
        seen.add(chunk_id)
        chunk = chunks[chunk_id]
        ordered.append(
            {
                "id": chunk.id,
                "document_id": chunk.document_id,
                "doc_type": chunk.doc_type,
                "job_id": chunk.job_id,
                "section": chunk.section,
                "title": chunk.title,
                "ordinal": chunk.ordinal,
                "text": chunk.text,
            }
        )
    return ordered
