"""Thread-safe document store with JSON persistence and an always-fresh BM25 index."""
from __future__ import annotations

import json
import threading
from pathlib import Path

from .ingest import annotate_versions, chunk_document, extract_pages, make_document
from .models import Document
from .retrieval import BM25Index


class DocumentStore:
    def __init__(self, path: Path, sample_dir: Path | None = None):
        self.path, self.sample_dir = path, sample_dir
        self._lock = threading.RLock()
        self.docs: list[Document] = []
        self.index = BM25Index([])
        self._load()

    # ---- persistence -------------------------------------------------
    def _load(self) -> None:
        with self._lock:
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self.docs = [make_document(d["name"], d["pages"], d["id"]) for d in raw]
                self._rebuild(save=False)
            else:
                self.load_samples()

    def _rebuild(self, save: bool = True) -> None:
        annotate_versions(self.docs)
        chunks = [c for d in self.docs for c in chunk_document(d)]
        self.index = BM25Index(chunks)
        if save:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps([{"id": d.id, "name": d.name, "pages": d.pages} for d in self.docs]),
                                 encoding="utf-8")

    # ---- operations --------------------------------------------------
    def add_file(self, name: str, data: bytes) -> Document:
        pages = extract_pages(name, data)
        with self._lock:
            self.docs = [d for d in self.docs if d.name != name]    # re-upload replaces
            doc = make_document(name, pages)
            self.docs.append(doc)
            self._rebuild()
            return doc

    def remove(self, doc_id: str) -> bool:
        with self._lock:
            before = len(self.docs)
            self.docs = [d for d in self.docs if d.id != doc_id]
            self._rebuild()
            return len(self.docs) < before

    def load_samples(self) -> None:
        with self._lock:
            self.docs = []
            if self.sample_dir and self.sample_dir.exists():
                for f in sorted(self.sample_dir.glob("*.txt")):
                    self.docs.append(make_document(f.name, extract_pages(f.name, f.read_bytes())))
            self._rebuild()

    def summary(self) -> list[dict]:
        with self._lock:
            counts: dict[str, int] = {}
            for c in self.index.chunks:
                counts[c.doc_id] = counts.get(c.doc_id, 0) + 1
            return [{"id": d.id, "name": d.name, "pages": len(d.pages), "date": d.date, "status": d.status,
                     "chunks": counts.get(d.id, 0)} for d in self.docs]
