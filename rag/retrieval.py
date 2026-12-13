"""Offline lexical hashing is a transparent fallback, not semantic model inference."""

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

OFFLINE_PROFILE = "offline-hash-v1:256"
STOP = frozenset(
    "the a an is are to of and or in for on with what which how must should policy".split()
)


def terms(text: str) -> set[str]:
    return {
        word
        for word in re.findall(r"[a-z0-9]+", text.casefold())
        if len(word) > 2 and word not in STOP
    }


def normalize(vector: list[float], dimensions: int) -> list[float]:
    if len(vector) != dimensions or any(not math.isfinite(v) for v in vector):
        raise ValueError("Invalid embedding dimensions/values")
    norm = math.sqrt(sum(v * v for v in vector))
    if not math.isfinite(norm) or norm <= 0:
        raise ValueError("Empty embedding")
    return [v / norm for v in vector]


def embed(text: str) -> list[float]:
    vector = [0.0] * 256
    for word, count in Counter(re.findall(r"[a-z0-9]+", text.casefold())).items():
        if word in STOP or len(word) <= 2:
            continue
        digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
        vector[int.from_bytes(digest[:4], "big") % 256] += (1 if digest[4] & 1 else -1) * count
    if not any(vector):
        return vector
    return normalize(vector, 256)


@dataclass(frozen=True)
class Evidence:
    chunk_id: str
    document_id: str
    title: str
    version: int
    page: int
    section: str | None
    text: str
    checksum: str
    score: float = 0.0

    def citation(self, label: str) -> dict[str, Any]:
        return {
            "id": label,
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "title": self.title,
            "version": self.version,
            "page": self.page,
            "section": self.section,
            "excerpt": self.text,
            "checksum": self.checksum,
            "relevance_score": self.score,
        }


def rank(
    question: str, candidates: list[Evidence], limit: int = 6, summary: bool = False
) -> list[Evidence]:
    from dataclasses import replace

    query = embed(question)
    query_terms = terms(question)
    scored = []
    for item in candidates:
        overlap = query_terms & terms(item.text)
        if not summary and (
            len(overlap) < min(2, len(query_terms))
            or not query_terms
            or len(overlap) / len(query_terms) < 0.2
        ):
            continue  # Reject hash collisions and weak one-word matches in longer questions.
        vector = embed(item.text)
        score = sum(a * b for a, b in zip(query, vector, strict=True))
        if summary or score > 0:
            scored.append(replace(item, score=score))
    scored.sort(key=lambda item: (-item.score, item.document_id, item.chunk_id))
    selected: list[Evidence] = []
    # Prefer source diversity, then fill remaining context by score.
    seen = set()
    for item in scored:
        if item.document_id not in seen:
            selected.append(item)
            seen.add(item.document_id)
        if len(selected) == limit:
            break
    for item in scored:
        if len(selected) >= limit:
            break
        if item not in selected:
            selected.append(item)
    return selected
