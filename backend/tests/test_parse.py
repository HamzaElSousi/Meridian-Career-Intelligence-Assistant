from __future__ import annotations

from io import BytesIO

from docx import Document

from app.ingestion.parse import parse_bytes


def _pdf(text: str) -> bytes:
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode()
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    objects[3] = b"4 0 obj\n" + objects[3] + b"endobj\n"
    header = b"%PDF-1.4\n"
    content = header
    offsets = [0]
    for part in objects:
        offsets.append(len(content))
        content += part
    xref_at = len(content)
    xref = [f"xref\n0 {len(offsets)}\n".encode(), b"0000000000 65535 f \n"]
    xref.extend(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])
    content += b"".join(xref)
    content += (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    )
    return content


def test_markdown_round_trip() -> None:
    text = parse_bytes("notes.md", b"# Role\n\n## Requirements\n\nPython and Kubernetes.\n")
    assert "Kubernetes" in text


def test_docx_paragraphs() -> None:
    document = Document()
    document.add_paragraph("Requirements")
    document.add_paragraph("Python and FHIR belong in this posting.")
    buffer = BytesIO()
    document.save(buffer)
    text = parse_bytes("role.docx", buffer.getvalue())
    assert "FHIR" in text
    assert "Python" in text


def test_pdf_text_extraction() -> None:
    text = parse_bytes("role.pdf", _pdf("Python FastAPI Kubernetes"))
    assert "Kubernetes" in text


def test_rejects_unknown_extension() -> None:
    try:
        parse_bytes("notes.exe", b"Python")
    except ValueError as exc:
        assert "PDF" in str(exc)
    else:
        raise AssertionError("expected a parse error")
