"""Deterministic citation verification (no second LLM call), tolerant of format variations."""
from __future__ import annotations

import re
from dataclasses import dataclass

NUMS = r"\d+(?:\s*(?:,|;|and|&|-|–)\s*\d+)*"
WORD = r"(?:sources?|src|docs?|documents?|refs?|references?)"
# [1]  [1, 2]  [Source 1]  【1】      (word optional)
SQUARE_RE = re.compile(rf"[\[【]\s*(?:{WORD}\s*#?\s*)?({NUMS})\s*[\]】]", re.I)
# (Source 1)  (Sources 1, 2)          (word REQUIRED, so "(2025)" is never a citation)
ROUND_RE = re.compile(rf"[(（]\s*{WORD}\s*#?\s*({NUMS})\s*[)）]", re.I)
FOOT_RE = re.compile(r"\[\^(\d+)\]")
CITE_RE = re.compile(r"\[(\d+)\]")

HARD_REFUSAL_RE = re.compile(r"not\s+in\s+(?:the\s+)?documents?", re.I)
SOFT_REFUSAL_RE = re.compile(
    r"\b(?:documents?|sources?|passages?|provided (?:text|information)) (?:do(?:es)? not|don't|doesn't|did not)\b"
    r"|\b(?:no (?:relevant )?(?:information|mention|details?|passage)|not (?:covered|mentioned|addressed|found))\b"
    r"|\bI (?:cannot|can't|could not|couldn't) find\b", re.I)


@dataclass
class CitationCheck:
    declined: bool
    cited: list[int]      # valid numbers that were used
    invalid: list[int]    # numbers outside 1..n (hallucinated sources)
    ok: bool              # declined, or has >=1 citation and none invalid
    normalized: str = ""  # answer text with every citation rewritten to [n]


def _expand(m: re.Match) -> str:
    """'1, 2' -> '[1][2]';  '1-3' -> '[1][2][3]'."""
    out: list[int] = []
    for part in re.split(r"\s*(?:,|;|and|&)\s*", m.group(1), flags=re.I):
        r = re.split(r"\s*[-–]\s*", part)
        if len(r) == 2 and r[0].isdigit() and r[1].isdigit() and 0 <= int(r[1]) - int(r[0]) < 10:
            out += range(int(r[0]), int(r[1]) + 1)
        else:
            out += [int(x) for x in r if x.isdigit()]
    return "".join(f"[{n}]" for n in out)


def normalize_answer(text: str) -> str:
    t = FOOT_RE.sub(lambda m: f"[{m.group(1)}]", text.strip())
    return ROUND_RE.sub(_expand, SQUARE_RE.sub(_expand, t))


def is_refusal(text: str) -> bool:
    head = re.sub(r"[*_`\"'#>\s]+", " ", text[:140]).strip()        # drop markdown noise
    return bool(HARD_REFUSAL_RE.search(head[:80]) or SOFT_REFUSAL_RE.search(head))


def verify_citations(answer: str, n_sources: int) -> CitationCheck:
    text = normalize_answer(answer)
    nums = [int(x) for x in CITE_RE.findall(text)]
    declined = is_refusal(text)
    invalid = sorted({x for x in nums if not 1 <= x <= n_sources})
    cited = sorted({x for x in nums if 1 <= x <= n_sources})
    return CitationCheck(declined, cited, invalid, declined or (bool(nums) and not invalid), text)