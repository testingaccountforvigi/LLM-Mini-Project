"""BM25 keyword retrieval with version-aware re-ranking."""
from __future__ import annotations

import math
import re
from collections import Counter

from .models import Chunk, Hit

STOPWORDS = set("a an the is are was were be been of to in on at for by with and or if do does did can could "
                "i we you it this that what when how which who my our their there from as about any".split())
HISTORICAL_RE = re.compile(r"last year|previous|earlier|before|formerly|\bold\b|used to|superseded|histor|\b20[0-2]\d\b", re.I)
K1, B = 1.5, 0.75


def tokenize(text: str) -> list[str]:
    words = [w for w in re.sub(r"[^a-z0-9\s]", " ", text.lower()).split() if w not in STOPWORDS]
    return [re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w for w in words]  # light stemming


def is_historical(query: str) -> bool:
    return bool(HISTORICAL_RE.search(query))


class BM25Index:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self.tf: list[Counter] = []
        self.df: Counter = Counter()
        total = 0
        for c in chunks:
            c.tokens = tokenize(f"{c.doc_name.rsplit('.', 1)[0]} {c.section} {c.text}")
            counts = Counter(c.tokens)
            self.tf.append(counts)
            self.df.update(counts.keys())
            total += len(c.tokens)
        self.avg_len = total / max(len(chunks), 1)

    def search(self, query: str, k: int = 5) -> list[Hit]:
        terms, n = set(tokenize(query)), len(self.chunks)
        historical = is_historical(query)
        hits: list[Hit] = []
        for chunk, tf in zip(self.chunks, self.tf):
            score = 0.0
            for t in terms:
                f = tf.get(t)
                if not f:
                    continue
                idf = math.log(1 + (n - self.df[t] + .5) / (self.df[t] + .5))
                score += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * len(chunk.tokens) / self.avg_len))
            if score <= 0:
                continue
            if chunk.status == "current":          # version-aware re-ranking
                score *= 0.9 if historical else 1.25
            elif chunk.status == "superseded":
                score *= 1.3 if historical else 0.3
            hits.append(Hit(chunk, score))
        return sorted(hits, key=lambda h: h.score, reverse=True)[:k]
