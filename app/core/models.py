"""Plain data classes shared by the core RAG modules (no web-framework imports)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Document:
    id: str
    name: str
    pages: list[str]
    series: str = ""
    date: str | None = None          # ISO date from the "Date:" header
    version_count: int = 1           # how many documents share this series
    is_latest: bool = True           # newest of its series?

    @property
    def status(self) -> str:
        if self.version_count <= 1:
            return "only"
        return "current" if self.is_latest else "superseded"


@dataclass
class Chunk:
    doc_id: str
    doc_name: str
    page: int
    section: str
    text: str
    date: str | None
    status: str                      # only | current | superseded
    tokens: list[str] = field(default_factory=list, repr=False)


@dataclass
class Hit:
    chunk: Chunk
    score: float
