"""Document ingestion: text extraction, metadata detection, version tagging, chunking."""
from __future__ import annotations

import io
import re
import uuid

from .models import Chunk, Document

DATE_RE = re.compile(r"Date:\s*(\d{4}-\d{2}-\d{2})")
FILE_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
SERIES_RE = re.compile(r"Series:\s*(.+)")
PAGE_SPLIT_RE = re.compile(r"\[\[Page \d+\]\]|\f")
SECTION_SPLIT_RE = re.compile(r"\n(?=(?:Section|Clause|Article)\s+[\d.]+)")
SECTION_HEAD_RE = re.compile(r"^(?:Section|Clause|Article)\s+[\d.]+(?:\s+[A-Z][^\n]{0,40})?")

CHUNK_WORDS = 140
CHUNK_STEP = 110          # 30-word overlap between neighbouring windows


class IngestError(ValueError):
    """Raised when a file cannot be turned into text pages."""


def extract_pages(filename: str, data: bytes) -> list[str]:
    """Return the text of each page of a PDF or plain-text file."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        from pypdf import PdfReader  # imported lazily: only needed for PDFs
        try:
            reader = PdfReader(io.BytesIO(data))
            pages = [(p.extract_text() or "").strip() for p in reader.pages]
        except Exception as exc:  # corrupt / encrypted file
            raise IngestError(f"Could not read PDF: {exc}") from exc
        if not any(pages):
            raise IngestError("PDF has no text layer (scanned image?). OCR is not supported.")
        return pages
    if lower.endswith((".txt", ".md")):
        text = data.decode("utf-8", errors="replace")
        pages = [p.strip() for p in PAGE_SPLIT_RE.split(text) if p.strip()]
        if len(pages) < 2 and len(text) > 3000:      # long unpaged text -> pseudo pages
            pages, cur = [], ""
            for para in re.split(r"\n\s*\n", text):
                if len(cur) + len(para) > 2500:
                    pages.append(cur.strip())
                    cur = ""
                cur += para + "\n\n"
            pages.append(cur.strip())
        if not pages:
            raise IngestError("File is empty.")
        return pages
    raise IngestError("Unsupported file type. Upload .pdf or .txt")


def detect_metadata(name: str, pages: list[str]) -> tuple[str, str | None]:
    """Series name (used to group versions) and effective date."""
    head = pages[0] if pages else ""
    m = DATE_RE.search(head) or FILE_DATE_RE.search(name)
    s = SERIES_RE.search(head)
    series = s.group(1) if s else re.sub(r"[\d_\-]+", " ", name.rsplit(".", 1)[0])
    return series.strip().lower(), (m.group(1) if m else None)


def make_document(name: str, pages: list[str], doc_id: str | None = None) -> Document:
    series, date = detect_metadata(name, pages)
    return Document(id=doc_id or uuid.uuid4().hex[:10], name=name, pages=pages, series=series, date=date)


def annotate_versions(docs: list[Document]) -> None:
    """Mark the newest document of each series as latest; older ones become superseded."""
    groups: dict[str, list[Document]] = {}
    for d in docs:
        groups.setdefault(d.series, []).append(d)
    for group in groups.values():
        newest = max((d.date or "") for d in group)
        for d in group:
            d.version_count = len(group)
            d.is_latest = len(group) == 1 or not d.date or d.date == newest


def chunk_document(doc: Document) -> list[Chunk]:
    """Split by section headings, then into overlapping word windows; keep page/section metadata."""
    out: list[Chunk] = []
    for page_no, page in enumerate(doc.pages, start=1):
        for part in SECTION_SPLIT_RE.split(page):
            text = part.strip()
            if len(text) < 25:
                continue
            m = SECTION_HEAD_RE.match(text)
            section = m.group(0) if m else ""
            words = text.split()
            for i in range(0, len(words), CHUNK_STEP):
                out.append(Chunk(doc.id, doc.name, page_no, section,
                                 " ".join(words[i:i + CHUNK_WORDS]), doc.date, doc.status))
                if i + CHUNK_WORDS >= len(words):
                    break
    return out
