"""Prompt templates. The refusal token is machine-checkable on purpose."""
from __future__ import annotations

from .models import Hit

REFUSAL_TOKEN = "NOT_IN_DOCUMENTS"

SYSTEM_PROMPT = f"""You answer questions using ONLY the numbered sources provided. Rules:
1. End every factual sentence with its source number in square brackets, exactly like [1] or [1][3]. Write only digits inside the brackets: never "Source 1", never "(1)", never "[1, 2]".
2. Use only source numbers that exist in the list.
3. If the sources do not contain the answer, your ENTIRE reply must be: {REFUSAL_TOKEN}: <one polite sentence saying the documents do not cover this>. Start with {REFUSAL_TOKEN}, no bold, no other text, no citations. Never guess and never use outside knowledge.
4. Sources marked SUPERSEDED are old versions. For current or present questions use only CURRENT sources. For questions about the past (previous, last year, earlier) use the SUPERSEDED source and mention its effective date.
5. For procedures give short numbered steps, each ending with a citation.
6. Be concise. Plain text only.

Example answer: Milk fat is tested at every delivery [1]. The analyser is calibrated weekly [1][2].
Example refusal: {REFUSAL_TOKEN}: The documents do not cover export policy."""


def build_user_prompt(question: str, hits: list[Hit]) -> str:
    blocks = []
    for i, h in enumerate(hits, start=1):
        c = h.chunk
        status = {"current": "CURRENT", "superseded": "SUPERSEDED"}.get(c.status, "only version")
        blocks.append(f"[{i}] Document: {c.doc_name} | Page: {c.page} | Section: {c.section or '-'} | "
                      f"Effective: {c.date or 'n/a'} | Status: {status}\n{c.text}")
    return "SOURCES:\n" + "\n\n".join(blocks) + f"\n\nQUESTION: {question}"
