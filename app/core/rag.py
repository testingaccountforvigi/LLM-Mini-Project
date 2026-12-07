"""The RAG pipeline: retrieve -> numbered prompt -> generate -> verify citations."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .citations import CitationCheck, verify_citations
from .prompts import REFUSAL_TOKEN, SYSTEM_PROMPT, build_user_prompt
from .store import DocumentStore

if TYPE_CHECKING:  # keeps the core importable without httpx (e.g. in unit tests)
    from .llm import LLM


@dataclass
class AnswerResult:
    answer: str
    check: CitationCheck
    sources: list[dict]

    def to_dict(self) -> dict:
        return {"answer": self.answer, "declined": self.check.declined, "sources": self.sources,
                "citations": {"cited": self.check.cited, "invalid": self.check.invalid, "ok": self.check.ok}}


class RagPipeline:
    def __init__(self, store: DocumentStore, llm: "LLM | None" = None, default_top_k: int = 5):
        self.store, self.llm, self.default_top_k = store, llm, default_top_k

    def answer(self, question: str, top_k: int | None = None, llm: "LLM | None" = None) -> AnswerResult:
        llm = llm or self.llm                      # per-request LLM (chosen in the UI) wins
        if llm is None:
            raise RuntimeError("No LLM configured")
        hits = self.store.index.search(question, top_k or self.default_top_k)
        sources = [{"n": i, "document": h.chunk.doc_name, "page": h.chunk.page, "section": h.chunk.section,
                    "date": h.chunk.date, "status": h.chunk.status, "text": h.chunk.text}
                   for i, h in enumerate(hits, start=1)]
        if not hits:   # nothing related at all: decline without spending an LLM call
            text = f"{REFUSAL_TOKEN}: No passage in the documents is related to this question."
            return AnswerResult(text, verify_citations(text, 0), sources)
        raw = llm.chat([{"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": build_user_prompt(question, hits)}], max_tokens=500)
        check = verify_citations(raw, len(hits))
        return AnswerResult(check.normalized, check, sources)   # normalized: every citation is now [n]