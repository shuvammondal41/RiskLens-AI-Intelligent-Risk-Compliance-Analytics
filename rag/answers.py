import hashlib
import re
from typing import Any

from rag.providers import Provider, ProviderError
from rag.retrieval import Evidence
from rag.security import flags

PROMPT_VERSION = "1.1.0"
SOURCE_LABEL = re.compile(r"\[\s*[Ss]\s*\d+")
NUMBER = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?%?")
TASKS = frozenset(
    {
        "policy_qa",
        "summarization",
        "comparison",
        "gap_analysis",
        "draft_finding",
        "control_recommendation",
        "mitigation_suggestion",
    }
)
ABSTAIN = "The answer cannot be determined from the available documents."


def _answer(
    question: str, task: str, evidence: list[Evidence], provider: Provider | None, facts: str = ""
) -> dict[str, Any]:
    if task not in TASKS or not 1 <= len(question.strip()) <= 2000 or len(facts) > 2000:
        raise ValueError("Invalid bounded question/task/facts")
    citations = [item.citation(f"S{i + 1}") for i, item in enumerate(evidence[:6])]
    result: dict[str, Any] = {
        "task": task,
        "mode": "grounded_generation" if provider else "offline_retrieval",
        "provider": provider.name if provider else "none",
        "external_called": False,
        "status": "insufficient_evidence",
        "answer": ABSTAIN,
        "citations": [],
        "uncertainty": ["Document evidence is not independent verification of business facts."],
        "human_review_required": True,
        "prompt_version": PROMPT_VERSION,
    }
    if flags(question + "\n" + facts):
        return result | {
            "status": "blocked_input",
            "uncertainty": ["Potential injection or sensitive input blocked."],
        }
    if any(
        flags(item.text) or hashlib.sha256(item.text.encode()).hexdigest() != item.checksum
        for item in evidence
    ):
        return result | {
            "status": "blocked_input",
            "uncertainty": ["Unsafe evidence excluded; review source document."],
        }
    if not citations or (task == "comparison" and len({c["document_id"] for c in citations}) < 2):
        return result
    if task in {"gap_analysis", "draft_finding"} and not facts.strip():
        return result | {
            "uncertainty": [
                "Business-condition evidence was not supplied; "
                "a gap or finding cannot be established."
            ]
        }
    if provider is None:
        return result | {
            "status": "retrieval_only",
            "citations": citations,
            "answer": ABSTAIN
            + " Offline retrieval supplies excerpts for review, not a generated conclusion.\n\n"
            + "\n\n".join(f"[{c['id']}] {c['excerpt']}" for c in citations),
            "uncertainty": [
                "Offline hybrid retrieval cannot infer compliance gaps, draft findings, "
                "compare policy meaning or generate recommendations. Read the source excerpts."
            ],
        }
    try:
        generated = provider.generate(
            {
                "task": task,
                "question": question,
                "user_supplied_facts": facts,
                "untrusted_evidence": citations,
            }
        )
        if (
            set(generated) != {"supported", "claims", "uncertainty"}
            or type(generated["supported"]) is not bool
        ):
            raise ProviderError("Invalid response schema")
        if (
            not isinstance(generated["uncertainty"], str)
            or len(generated["uncertainty"]) > 2000
            or flags(generated["uncertainty"])
            or SOURCE_LABEL.search(generated["uncertainty"])
        ):
            raise ProviderError("Invalid uncertainty")
        if not generated["supported"]:
            return result | {"uncertainty": ["Model abstained. Human review required."]}
        claims = generated["claims"]
        if not isinstance(claims, list) or not 1 <= len(claims) <= 8:
            raise ProviderError("Evidence required for each claim")
        available = {c["id"]: c for c in citations}
        used = set()
        sentences = []
        for claim in claims:
            if not isinstance(claim, dict) or set(claim) != {"text", "sources"}:
                raise ProviderError("Invalid claim")
            text = claim["text"]
            if (
                not isinstance(text, str)
                or not text.strip()
                or len(text) > 1200
                or flags(text)
                or SOURCE_LABEL.search(text)
            ):
                raise ProviderError("Invalid claim content")
            refs = claim["sources"]
            if not isinstance(refs, list) or not 1 <= len(refs) <= 6:
                raise ProviderError("Citation required")
            labels = []
            for ref in refs:
                if (
                    not isinstance(ref, dict)
                    or set(ref) != {"id", "quote"}
                    or not isinstance(ref["id"], str)
                    or ref["id"] in labels
                    or ref["id"] not in available
                    or not isinstance(ref["quote"], str)
                    or len(ref["quote"].strip()) < 10
                    or len(ref["quote"]) > 1000
                    or ref["quote"] not in available[ref["id"]]["excerpt"]
                ):
                    raise ProviderError("Unverifiable citation")
                used.add(ref["id"])
                labels.append(ref["id"])
            quoted = " ".join(ref["quote"] for ref in refs)
            if set(NUMBER.findall(text)) - set(NUMBER.findall(quoted)):
                raise ProviderError("Claim includes an uncited number")
            # A real citation can accompany an invented interpretation. Only return
            # the validated source passages, never free-form provider assertions.
            for ref in refs:
                sentence = f"[{ref['id']}] {ref['quote']}"
                if sentence not in sentences:
                    sentences.append(sentence)
        selected = [c for c in citations if c["id"] in used]
        if task == "comparison" and len({c["document_id"] for c in selected}) < 2:
            raise ProviderError("Both compared sources required")
        return result | {
            "status": "answered",
            "answer": "\n\n".join(sentences),
            "citations": selected,
            "uncertainty": [
                "Model-selected quotations only. Review full context before use.",
            ],
        }
    except (ProviderError, ValueError, TypeError, KeyError):
        return result | {
            "status": "provider_error",
            "answer": ABSTAIN,
            "uncertainty": [
                "Provider failed or output/citations were invalid; no generated answer accepted."
            ],
        }


def answer(
    question: str, task: str, evidence: list[Evidence], provider: Provider | None, facts: str = ""
) -> dict[str, Any]:
    result = _answer(question, task, evidence, provider, facts)
    trace = provider.trace if provider else None
    result.update(
        {
            "external_called": bool(
                trace and (trace.embedding_responses or trace.generation_responses)
            ),
            "external_request_attempted": bool(
                trace and (trace.embedding_attempts or trace.generation_attempts)
            ),
            "external_generation_called": bool(trace and trace.generation_responses),
            "external_embedding_called": bool(trace and trace.embedding_responses),
        }
    )
    return result
