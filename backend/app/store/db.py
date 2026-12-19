from __future__ import annotations

import sqlite3
from pathlib import Path

from app.domain import Chunk, Document


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    doc_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    doc_type TEXT NOT NULL,
                    job_id TEXT,
                    section TEXT NOT NULL,
                    ordinal INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    title TEXT NOT NULL,
                    FOREIGN KEY(document_id) REFERENCES documents(id)
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);
                """
            )

    def document_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()
        return int(row["n"])

    def clear(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chunks")
            conn.execute("DELETE FROM documents")

    def insert(self, document: Document, chunks: list[Chunk]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO documents (id, doc_type, title, filename, text, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    document.id,
                    document.doc_type,
                    document.title,
                    document.filename,
                    document.text,
                    document.created_at,
                ),
            )
            conn.executemany(
                """
                INSERT INTO chunks (
                    id, document_id, doc_type, job_id, section, ordinal, text, title
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        chunk.id,
                        chunk.document_id,
                        chunk.doc_type,
                        chunk.job_id,
                        chunk.section,
                        chunk.ordinal,
                        chunk.text,
                        chunk.title,
                    )
                    for chunk in chunks
                ],
            )

    def delete(self, document_id: str) -> bool:
        with self._connect() as conn:
            conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
            cursor = conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            return cursor.rowcount > 0

    def delete_resumes(self) -> None:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id FROM documents WHERE doc_type = 'resume'"
            ).fetchall()
            for row in rows:
                conn.execute("DELETE FROM chunks WHERE document_id = ?", (row["id"],))
                conn.execute("DELETE FROM documents WHERE id = ?", (row["id"],))

    def get(self, document_id: str) -> Document | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
        return None if row is None else _document(row)

    def get_resume(self) -> Document | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM documents
                WHERE doc_type = 'resume'
                ORDER BY created_at DESC
                LIMIT 1
                """
            ).fetchone()
        return None if row is None else _document(row)

    def list_documents(self) -> list[Document]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY created_at ASC, id ASC"
            ).fetchall()
        return [_document(row) for row in rows]

    def list_jobs(self) -> list[Document]:
        return [doc for doc in self.list_documents() if doc.doc_type == "job"]

    def list_chunks(self) -> list[Chunk]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM chunks
                ORDER BY document_id ASC, ordinal ASC
                """
            ).fetchall()
        return [_chunk(row) for row in rows]

    def chunks_for(self, document_id: str) -> list[Chunk]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM chunks
                WHERE document_id = ?
                ORDER BY ordinal ASC
                """,
                (document_id,),
            ).fetchall()
        return [_chunk(row) for row in rows]

    def get_chunk(self, chunk_id: str) -> Chunk | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
        return None if row is None else _chunk(row)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn


def _document(row: sqlite3.Row) -> Document:
    return Document(
        id=row["id"],
        doc_type=row["doc_type"],
        title=row["title"],
        filename=row["filename"],
        text=row["text"],
        created_at=row["created_at"],
    )


def _chunk(row: sqlite3.Row) -> Chunk:
    return Chunk(
        id=row["id"],
        document_id=row["document_id"],
        doc_type=row["doc_type"],
        job_id=row["job_id"],
        section=row["section"],
        ordinal=row["ordinal"],
        text=row["text"],
        title=row["title"],
    )
