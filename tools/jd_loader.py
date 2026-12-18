"""Load job description text from uploaded files (PDF, DOCX, plain text).

Returns the same dict shape as scrape_jd so the parse node can treat both the same.
"""
from __future__ import annotations

import zipfile
from io import BytesIO
from xml.etree import ElementTree as ET

_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MAX_BYTES = 8 * 1024 * 1024  # 8 MiB


def _docx_text(data: bytes) -> str:
    """DOCX is a zip; paragraph text lives in word/document.xml."""
    with zipfile.ZipFile(BytesIO(data)) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    paras = []
    for p in root.iter(f"{_W_NS}p"):
        texts = [t.text for t in p.iter(f"{_W_NS}t") if t.text]
        if texts:
            paras.append("".join(texts))
    return "\n".join(paras)


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts).strip()


def load_jd_file(filename: str, data: bytes) -> dict:
    """Return the same shape as scrape_jd: url (file:…), markdown, error."""
    ref = f"file:{filename or 'upload'}"
    if len(data) > _MAX_BYTES:
        return {"url": ref, "markdown": "", "error": f"File too large (max {_MAX_BYTES // (1024 * 1024)} MiB)"}
    ext = (filename or "").rsplit(".", 1)[-1].lower() if filename and "." in filename else ""
    try:
        if ext in ("md", "markdown", "txt", "text"):
            text = data.decode("utf-8", errors="replace").strip()
        elif ext == "docx":
            text = _docx_text(data).strip()
        elif ext == "pdf":
            text = _pdf_text(data).strip()
        else:
            return {
                "url": ref,
                "markdown": "",
                "error": "Unsupported file type. Use .pdf, .docx, .md, or .txt",
            }
        if not text:
            return {"url": ref, "markdown": "", "error": "File contained no extractable text"}
        return {"url": ref, "markdown": text, "error": None}
    except Exception as exc:
        return {"url": ref, "markdown": "", "error": f"{type(exc).__name__}: {exc}"}
