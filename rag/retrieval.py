"""Hybrid retrieval on authorized content. Sparse domain concepts, no remote inference."""

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

OFFLINE_PROFILE = "offline-hash-v1:256"
RANK_PROFILE = "local-idf-concepts-v1"
# Disjoint synonym sets define sparse semantic dimensions. They contain no answers,
# source identities or benchmark labels. Unknown terms retain their own dimension.
_GROUPS = (
    "vendor vendors supplier suppliers counterparty counterparties",
    "payment payments disbursement disbursements payout payouts remittance settlement",
    "invoice invoices billing bill bills",
    "receipt receipts delivery deliveries shipment shipments",
    "order orders",
    "procurement purchase purchases purchasing",
    "risk risks",
    "bank banking",
    "amount amounts value values",
    "employee employees personnel staff worker workers",
    "expense expenses expenditure expenditures",
    "verify verification verified validate validation confirm confirmation",
    "approval approvals approve approves approved "
    "authorization authorize authorized consent signoff",
    "review reviews reviewed examine examination",
    "grant grants granted",
    "deadline deadlines timeframe timeframes",
    "limit limits threshold thresholds ceiling cap",
    "revoke revoked revocation withdraw",
    "exception exceptions breach breaches violation violations",
    "mitigate mitigation remediation remediate corrective",
    "close closed closure",
    "evidence documentation proof",
    "duplicate duplicates duplicated repeated repetition",
    "retain retained retention keep",
    "external outside thirdparty",
    "change changes changing changed modification modifications",
    "independent independently",
    "control controls safeguard safeguards",
    "access permissions permission",
    "audit audits auditing",
    "finding findings",
    "confidential sensitive restricted",
    "currency currencies",
    "price prices pricing",
    "account accounts",
    "require required requirements requires mandatory",
    "before prior precede precedes",
    "execution execute executed",
    "register onboarding activation",
)
_CONCEPT = {w: group.split()[0] for group in _GROUPS for w in group.split()}


def semantic_vector(text: str) -> set[str]:
    """Binary sparse concept vector, represented by its non-zero dimensions."""
    return {_CONCEPT.get(w, w) for w in terms(text)}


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

    query = terms(question)
    meaning = semantic_vector(question)
    tokens = [terms(item.text) for item in candidates]
    # Local IDF is computed strictly after ACL and source filters.
    df = Counter(word for words in tokens for word in words)
    weights = {w: 1 + math.log((1 + len(tokens)) / (1 + df[w])) for w in query}
    scored = []
    for item, words in zip(candidates, tokens, strict=True):
        dimensions = {_CONCEPT.get(w, w) for w in words}
        matched = meaning & dimensions
        coverage = len(matched) / max(1, len(meaning))
        # A pair of generic aliases alone cannot establish the topic of a longer question.
        if not summary and len(query & words) < 2 and coverage < 0.5:
            continue
        if not summary and (not matched or len(matched) < min(2, len(meaning)) or coverage < 0.2):
            continue
        cosine = len(matched) / math.sqrt(max(1, len(meaning) * len(dimensions)))
        lexical = sum(weights[w] for w in sorted(query & words)) / (
            sum(weights[w] for w in sorted(query)) or 1
        )
        score = 0.45 * lexical + 0.35 * coverage + 0.2 * cosine
        scored.append(replace(item, score=score))
    scored.sort(key=lambda item: (-item.score, item.document_id, item.chunk_id))
    if scored and not summary:
        # Do not pad citations with tangential passages simply to fill the budget.
        scored = [item for item in scored if item.score >= 0.52 * scored[0].score]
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
