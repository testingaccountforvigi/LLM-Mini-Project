"""LLM-assisted test-question generation for the Test lab page."""
from __future__ import annotations

import json
import re

from typing import TYPE_CHECKING
from .models import Document

if TYPE_CHECKING:  # keeps the core importable without httpx (e.g. in unit tests)
    from .llm import LLM

TYPES = {"direct", "multi-step", "conditional", "version", "unanswerable"}
FORMAT = 'Return JSON: {"questions":[{"type":"...","q":"...","expected":"short expected answer"}]}'


def _context(docs: list[Document]) -> str:
    text = "\n\n".join(f"### {d.name} ({d.date or 'undated'})\n" + "\n".join(d.pages)[:2200] for d in docs)
    return text[:11000]


def _parse_json(raw: str) -> dict:
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    start, end = raw.find("{"), raw.rfind("}")
    return json.loads(raw[start:end + 1])


def _ask(llm: LLM, ctx: str, task: str) -> list[dict]:
    raw = llm.chat([{"role": "user", "content": f"Documents:\n{ctx}\n\n{task}\n{FORMAT}"}], json_mode=True, max_tokens=4000)
    return _parse_json(raw).get("questions", [])


def generate_questions(llm: LLM, docs: list[Document], n_answerable: int = 30, n_unanswerable: int = 10) -> list[dict]:
    ctx = _context(docs)
    ans = _ask(llm, ctx, f"Write exactly {n_answerable} different, realistic questions a user would ask that these documents DO "
               'answer: ~47% type "direct", ~27% "multi-step", ~13% "conditional" (can I do X and Y together), ~13% "version" '
               '(current vs previous/last year; use "direct" if no versioned documents). Each expected answer must name the section.')
    un = _ask(llm, ctx, f"Write exactly {n_unanswerable} realistic questions on the same domain that these documents do NOT answer "
              '(absent policies, topics or figures). Use type "unanswerable" and expected "Decline: not in documents".')
    out = [{"type": q.get("type") if q.get("type") in TYPES else "direct", "q": q["q"], "expected": q.get("expected", "")}
           for q in ans[:n_answerable] if q.get("q")]
    out += [{"type": "unanswerable", "q": q["q"], "expected": q.get("expected", "Decline: not in documents")}
            for q in un[:n_unanswerable] if q.get("q")]
    return out
