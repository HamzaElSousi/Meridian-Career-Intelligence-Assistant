from __future__ import annotations

from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader


class ParseError(ValueError):
    pass


_TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}
_ALLOWED = _TEXT_EXTENSIONS | {".pdf", ".docx"}


def parse_bytes(filename: str, data: bytes) -> str:
    if not data:
        raise ParseError("The file is empty.")
    if data.startswith(b"%PDF"):
        return _clean(parse_pdf(data))
    if data[:2] == b"PK":
        return _clean(parse_docx(data))
    extension = Path(filename or "").suffix.lower()
    if extension not in _ALLOWED and extension != "":
        raise ParseError("Upload a PDF, DOCX, TXT, or Markdown file.")
    if extension == ".pdf":
        return _clean(parse_pdf(data))
    if extension == ".docx":
        return _clean(parse_docx(data))
    try:
        return _clean(data.decode("utf-8"))
    except UnicodeDecodeError as exc:
        raise ParseError("Text files must be UTF-8.") from exc


def parse_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(data))
    except Exception as exc:
        raise ParseError("That PDF could not be read.") from exc
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            raise ParseError("Encrypted PDFs are not supported.") from exc
    pages: list[str] = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    text = "\n\n".join(pages).strip()
    if not text:
        raise ParseError(
            "No text found in that PDF. Scanned image PDFs need OCR, which this app does not run."
        )
    return text


def parse_docx(data: bytes) -> str:
    try:
        document = Document(BytesIO(data))
    except Exception as exc:
        raise ParseError("That DOCX could not be read.") from exc
    parts: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = ""
        if paragraph.style is not None and paragraph.style.name:
            style_name = paragraph.style.name.lower()
        if style_name.startswith("heading"):
            parts.append(f"# {text}")
        else:
            parts.append(text)
    for table in document.tables:
        for row in table.rows:
            cells: list[str] = []
            seen: set[str] = set()
            for cell in row.cells:
                text = cell.text.strip()
                if text and text not in seen:
                    seen.add(text)
                    cells.append(text)
            if cells:
                parts.append(" | ".join(cells))
    return "\n\n".join(parts).strip()


def _clean(text: str) -> str:
    normalized = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        raise ParseError("No text found in that file.")
    return normalized
