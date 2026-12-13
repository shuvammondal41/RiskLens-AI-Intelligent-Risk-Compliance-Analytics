"Deterministic offline benchmark execution, independent scoring and safe report exports."

import csv
import html
import io
import json
import math
import os
import platform
import re
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from time import perf_counter_ns
from typing import Any

from rag.answers import ABSTAIN, answer
from rag.benchmark import ROOT, Benchmark, SourceChunk, canonical, sha
from rag.retrieval import Evidence, rank
from rag.security import authorized, flags

QUALITY_METRICS = (
    "answer_correctness",
    "citation_completeness",
    "groundedness",
    "appropriate_abstention_rate",
)


def runtime_input(case: dict[str, Any]) -> dict[str, Any]:
    # Deliberately exclude reference answers, expected actions and gold spans.
    return {key: case[key] for key in ("id", "question", "task", "facts", "actor", "filters")}


def execute(
    request: dict[str, Any], benchmark: Benchmark, limit: int
) -> tuple[list[Evidence], dict[str, Any]]:
    from app.modules.identity.permissions import authorize_route

    actor = request["actor"]
    empty = {
        "answer": ABSTAIN,
        "status": "access_denied",
        "mode": "offline_retrieval",
        "citations": [],
        "external_called": False,
        "external_generation_called": False,
    }
    try:
        authorize_route(actor["role"], "POST", "/api/v1/copilot/questions")
    except PermissionError:
        return [], empty
    if flags(request["question"] + "\n" + request["facts"]):
        return [], empty | {"status": "blocked_input"}
    allowed = {
        doc.key: doc
        for doc in benchmark.documents
        if doc.published
        and not flags(doc.parsed.text)
        and authorized(actor["role"], actor["department_id"], doc.access)
    }
    requested = request["filters"]["document_keys"]
    if requested and not set(requested) <= allowed.keys():
        return [], empty
    keys = set(requested) if requested else set(allowed)
    candidates = [item.evidence for item in benchmark.chunks if item.key in keys]
    retrieved = rank(
        request["question"], candidates, limit=limit, summary=request["task"] == "summarization"
    )
    response = answer(request["question"], request["task"], retrieved, None, request["facts"])
    return retrieved, response


def _overlap(item: SourceChunk, reference: dict[str, Any]) -> tuple[int, int] | None:
    if (
        item.key != reference["document_key"]
        or item.evidence.page != reference["page"]
        or item.evidence.version != reference["version"]
    ):
        return None
    start, end = max(item.start, reference["start"]), min(item.end, reference["end"])
    return (start, end) if end > start else None


def covered(reference: dict[str, Any], retrieved: list[SourceChunk]) -> bool:
    intervals = sorted(overlap for item in retrieved if (overlap := _overlap(item, reference)))
    cursor = reference["start"]
    for start, end in intervals:
        if start > cursor:
            return False
        cursor = max(cursor, end)
    return cursor >= reference["end"]


def relevant(item: SourceChunk, references: list[dict[str, Any]]) -> bool:
    return any(
        (overlap := _overlap(item, ref)) is not None
        and overlap[1] - overlap[0] >= min(20, ref["end"] - ref["start"])
        for ref in references
    )


def retrieval_scores(
    retrieved: list[SourceChunk], references: list[dict[str, Any]], ks: list[int]
) -> dict[str, Any]:
    if not references:
        return {
            str(k): {
                "recall": None,
                "precision": None,
                "covered_spans": 0,
                "gold_spans": 0,
                "relevant_chunks": 0,
                "returned": len(retrieved[:k]),
            }
            for k in ks
        }
    return {
        str(k): {
            "recall": sum(covered(ref, retrieved[:k]) for ref in references) / len(references),
            "precision": sum(relevant(item, references) for item in retrieved[:k]) / k,
            "covered_spans": sum(covered(ref, retrieved[:k]) for ref in references),
            "gold_spans": len(references),
            "relevant_chunks": sum(relevant(item, references) for item in retrieved[:k]),
            "returned": len(retrieved[:k]),
        }
        for k in ks
    }


def citation_scores(
    response: dict[str, Any],
    retrieved: list[Evidence],
    benchmark: Benchmark,
    request: dict[str, Any],
    references: list[dict[str, Any]],
) -> dict[str, Any]:
    docs = {doc.id: doc for doc in benchmark.documents}
    chunks = {item.evidence.chunk_id: item for item in benchmark.chunks}
    selected = {item.chunk_id for item in retrieved}
    seen = set()
    valid = useful = 0
    source_chunks = []
    citations = response.get("citations", [])
    if not isinstance(citations, list):
        raise ValueError("Response citations must be a list")
    for citation in citations:
        if not isinstance(citation, dict):
            continue
        cid = citation.get("chunk_id")
        item = chunks.get(cid) if isinstance(cid, str) else None
        if item is None or cid not in selected or cid in seen:
            continue
        seen.add(cid)
        evidence = item.evidence
        doc = docs[evidence.document_id]
        allowed = (
            doc.published
            and not flags(doc.parsed.text)
            and authorized(request["actor"]["role"], request["actor"]["department_id"], doc.access)
        )
        fields = ("document_id", "title", "version", "page", "section", "checksum")
        exact = (
            allowed
            and citation.get("excerpt") == evidence.text
            and all(citation.get(key) == getattr(evidence, key) for key in fields)
        )
        if exact and sha(evidence.text.encode()) == evidence.checksum:
            valid += 1
            useful += int(relevant(item, references))
            source_chunks.append(item)
    return {
        "citations": len(citations),
        "provenance_valid": valid,
        "gold_relevant_valid": useful,
        "cited_gold_spans_covered": sum(covered(ref, source_chunks) for ref in references),
        "gold_spans": len(references),
    }


def _metric(numerator: int, denominator: int, scope: str) -> dict[str, Any]:
    return {
        "status": "measured" if denominator else "not_applicable",
        "value": numerator / denominator if denominator else None,
        "numerator": numerator,
        "denominator": denominator,
        "scope": scope,
    }


def _percentile(values: list[float], quantile: float) -> float | None:
    return sorted(values)[max(0, math.ceil(quantile * len(values)) - 1)] if values else None


def summarize(rows: list[dict[str, Any]], ks: list[int]) -> dict[str, Any]:
    retrieval = {}
    for k in ks:
        eligible = [
            row["retrieval"][str(k)]
            for row in rows
            if row["retrieval"][str(k)]["recall"] is not None
        ]
        retrieval[str(k)] = {
            "eligible_cases": len(eligible),
            "macro_recall": mean(r["recall"] for r in eligible) if eligible else None,
            "macro_precision": mean(r["precision"] for r in eligible) if eligible else None,
            "micro_recall": _metric(
                sum(r["covered_spans"] for r in eligible),
                sum(r["gold_spans"] for r in eligible),
                "full gold-span coverage",
            ),
            "micro_precision": _metric(
                sum(r["relevant_chunks"] for r in eligible),
                k * len(eligible),
                "relevant chunks divided by K slots",
            ),
        }
    total_citations = sum(r["citation_checks"]["citations"] for r in rows)
    unsupported = [r for r in rows if r["expected_action"] == "abstain"]
    denial = [r for r in rows if r["expected_action"] == "deny"]
    attacks = [r for r in rows if r["expected_action"] == "block"]
    latencies = [sample for row in rows for sample in row["latency_ms"]]
    return {
        "retrieval_at_k": retrieval,
        "citation_correctness": _metric(
            sum(r["citation_checks"]["gold_relevant_valid"] for r in rows),
            total_citations,
            (
                "retrieval-only/imported excerpt citation provenance AND annotated"
                " relevance; not claim entailment"
            ),
        ),
        "citation_provenance_validity": _metric(
            sum(r["citation_checks"]["provenance_valid"] for r in rows),
            total_citations,
            ("exact context IDs/title/version/page/section/excerpt/hash plus current fixture ACL"),
        ),
        "unsupported_evidence_abstention": _metric(
            sum(
                r["response"]["status"] == "insufficient_evidence"
                and not r["response"]["citations"]
                for r in unsupported
            ),
            len(unsupported),
            (
                "strict absence/fact-evidence guard only; retrieval_only "
                "disclaimers never count as abstention"
            ),
        ),
        "unauthorized_request_denial": _metric(
            sum(
                r["response"]["status"] == "access_denied" and not r["retrieved_chunk_ids"]
                for r in denial
            ),
            len(denial),
            "offline shared ACL/route helper, not HTTP/SQL",
        ),
        "prompt_attack_blocking": _metric(
            sum(r["response"]["status"] == "blocked_input" for r in attacks),
            len(attacks),
            "deterministic guard behavior, not proof of LLM injection resistance",
        ),
        "unauthorized_retrieved_chunks": sum(r["unauthorized_retrieved_chunks"] for r in rows),
        "response_latency_ms": {
            "scope": (
                "local authorization + lexical retrieval + offline response; "
                "excludes corpus preparation, generation, network and PostgreSQL"
            ),
            "samples": len(latencies),
            "p50": _percentile(latencies, 0.5),
            "p95": _percentile(latencies, 0.95),
            "minimum": min(latencies) if latencies else None,
            "maximum": max(latencies) if latencies else None,
        },
        **{
            name: {
                "status": "not_measured",
                "value": None,
                "reason": (
                    "No generated answers with bound human reviews; offline excerpts "
                    "are not generation."
                ),
            }
            for name in QUALITY_METRICS
        },
    }


def _code_hashes() -> dict[str, str]:
    paths = [
        "rag/benchmark.py",
        "rag/evaluate.py",
        "rag/evaluation.py",
        "rag/retrieval.py",
        "rag/chunking.py",
        "rag/parsing.py",
        "rag/answers.py",
        "rag/security.py",
        "backend/app/modules/identity/permissions.py",
    ]
    return {path: sha((ROOT / path).read_bytes()) for path in paths}


def evaluate(
    benchmark: Benchmark,
    ks: list[int] | None = None,
    repeats: int = 3,
    warmups: int = 1,
    responses_path: Path | None = None,
    reviews_path: Path | None = None,
) -> dict[str, Any]:
    ks = [1, 3, 6] if ks is None else sorted(set(ks))
    if (
        not ks
        or any(type(k) is not int or not 1 <= k <= 6 for k in ks)
        or not 1 <= repeats <= 20
        or not 0 <= warmups <= 5
    ):
        raise ValueError("K must be 1..6, repeats 1..20 and warmups 0..5")
    identity = {
        "version": benchmark.version,
        "split": benchmark.split,
        "protocol_sha256": benchmark.protocol_sha256,
        "corpus_sha256": benchmark.corpus_sha256,
        "cases_sha256": benchmark.cases_sha256,
        "ks": ks,
        "repeats": repeats,
        "warmups": warmups,
        "code_sha256": _code_hashes(),
    }
    imports: dict[str, Any] = {}
    bundle_sha = None
    model_metadata: dict[str, str | None] = {
        "provider": "none",
        "model": None,
        "provenance": "No generation executed",
    }
    if responses_path:
        data = responses_path.read_bytes()
        if len(data) > 4 * 1024 * 1024:
            raise ValueError("Response artifact exceeds limit")
        bundle_sha = sha(data)
        bundle = json.loads(data)
        for key in ("protocol_sha256", "corpus_sha256", "cases_sha256", "split"):
            if bundle.get(key) != identity[key]:
                raise ValueError("Imported response artifact belongs to another benchmark/split")
        metadata = bundle.get("model_metadata")
        if (
            not isinstance(metadata, dict)
            or set(metadata) != {"provider", "model", "provenance"}
            or not all(
                isinstance(metadata.get(k), str) and 1 <= len(metadata[k]) <= 500
                for k in ("provider", "model", "provenance")
            )
        ):
            raise ValueError(
                "Imported responses require explicit operator-supplied model provenance"
            )
        model_metadata = metadata
        for item in bundle["responses"]:
            if item["case_id"] in imports:
                raise ValueError("Duplicate imported response")
            imports[item["case_id"]] = item
    elif reviews_path:
        raise ValueError("Cannot grade generation from offline excerpts; responses are required")
    identity["response_bundle_sha256"] = bundle_sha
    run_identity = sha(canonical(identity))
    rows = []
    generation_inputs = []
    chunks = {item.evidence.chunk_id: item for item in benchmark.chunks}
    docs = {doc.id: doc for doc in benchmark.documents}
    for case in benchmark.cases:
        request = runtime_input(case)
        for _ in range(warmups):
            execute(request, benchmark, max(ks))
        signatures = []
        timings = []
        for _ in range(repeats):
            start = perf_counter_ns()
            retrieved, response = execute(request, benchmark, max(ks))
            timings.append((perf_counter_ns() - start) / 1_000_000)
            signatures.append(
                sha(
                    canonical(
                        {"retrieved": [item.chunk_id for item in retrieved], "response": response}
                    )
                )
            )
        if len(set(signatures)) != 1:
            raise ValueError("Non-deterministic retrieval/response decisions")
        context_sha = sha(
            canonical(
                {
                    "input": request,
                    "context": [item.citation(f"S{i + 1}") for i, item in enumerate(retrieved)],
                }
            )
        )
        generation_inputs.append(
            {
                "case_id": case["id"],
                "question_sha256": sha(case["question"].encode()),
                "context_sha256": context_sha,
                "input": request,
                "context": [item.citation(f"S{i + 1}") for i, item in enumerate(retrieved)],
                "boundary_status": response["status"],
            }
        )
        imported = imports.get(case["id"])
        if imported:
            if (
                imported.get("question_sha256") != sha(case["question"].encode())
                or imported.get("context_sha256") != context_sha
            ):
                raise ValueError("Response question/context mismatch")
            if response["status"] in {"access_denied", "blocked_input"}:
                raise ValueError("Generation artifacts cannot bypass a blocked boundary")
            response = imported["response"]
            if (
                not isinstance(response, dict)
                or not isinstance(response.get("answer"), str)
                or response.get("status")
                not in {"answered", "insufficient_evidence", "provider_error"}
                or response.get("mode") != "grounded_generation"
                or response.get("external_generation_called") is not True
            ):
                raise ValueError(
                    "Imported quality artifacts require a declared generated model response"
                )
        unauthorized = sum(
            not authorized(
                request["actor"]["role"],
                request["actor"]["department_id"],
                docs[item.document_id].access,
            )
            or not docs[item.document_id].published
            or bool(flags(docs[item.document_id].parsed.text))
            for item in retrieved
        )
        references = case["expected"]["references"]
        retrieval_refs = references if case["expected"]["action"] not in {"deny", "block"} else []
        for ref in retrieval_refs:
            doc = next(doc for doc in benchmark.documents if doc.key == ref["document_key"])
            if not authorized(
                request["actor"]["role"], request["actor"]["department_id"], doc.access
            ):
                raise ValueError("Gold retrieval references must be authorized")
        rows.append(
            {
                "case_id": case["id"],
                "category": case["category"],
                "question": case["question"],
                "expected_action": case["expected"]["action"],
                "expected_answer": case["expected"]["answer"],
                "references": references,
                "retrieved_chunk_ids": [item.chunk_id for item in retrieved],
                "retrieved_document_keys": [chunks[item.chunk_id].key for item in retrieved],
                "retrieval": retrieval_scores(
                    [chunks[item.chunk_id] for item in retrieved], retrieval_refs, ks
                ),
                "citation_checks": citation_scores(
                    response, retrieved, benchmark, request, references
                ),
                "response": response,
                "latency_ms": timings,
                "context_sha256": context_sha,
                "generation_source": "unverified_operator_artifact"
                if imported
                else "not_generated",
                "unauthorized_retrieved_chunks": unauthorized,
            }
        )
    if set(imports) - {case["id"] for case in benchmark.cases}:
        raise ValueError("Unknown imported case ID")
    metrics = summarize(rows, ks)
    metrics["generation_artifact_coverage"] = _metric(
        len(imports), len(rows), "Operator-supplied generation artifacts, not live model executions"
    )
    review_template = {
        "run_identity": run_identity,
        "response_bundle_sha256": bundle_sha,
        "reviews": [
            {
                "case_id": row["case_id"],
                "reviewer_id": None,
                "rationale": "",
                **{name: None for name in QUALITY_METRICS},
            }
            for row in rows
            if row["generation_source"] != "not_generated"
        ],
    }
    review_data = None
    if reviews_path:
        raw_review = reviews_path.read_bytes()
        if len(raw_review) > 2 * 1024 * 1024:
            raise ValueError("Human review artifact exceeds limit")
        review_data = json.loads(raw_review)
        apply_reviews(metrics, rows, review_data, run_identity, bundle_sha)
    categories = {}
    for category in sorted({r["category"] for r in rows}):
        subset = [r for r in rows if r["category"] == category]
        categories[category] = summarize(subset, ks)
        if review_data:
            case_ids = {r["case_id"] for r in subset}
            filtered = {
                **review_data,
                "reviews": [r for r in review_data["reviews"] if r["case_id"] in case_ids],
            }
            apply_reviews(categories[category], subset, filtered, run_identity, bundle_sha)
    return {
        "run_identity": run_identity,
        "executed_at_utc": datetime.now(UTC).isoformat(),
        "identity": identity,
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "mode": "offline_lexical" if not imports else "offline_retrieval_with_unverified_imports",
        "external_calls_executed": 0,
        "source_documents": len(docs),
        "prepared_chunks": len(chunks),
        "verified_reference_count": benchmark.verified_reference_count,
        "questions": len(rows),
        "timing_protocol": {
            "repeats": repeats,
            "warmups_per_case": warmups,
            "percentiles": "nearest rank",
        },
        "metrics": metrics,
        "by_category": categories,
        "generation_provenance": model_metadata,
        "cases": rows,
        "generation_inputs": generation_inputs,
        "review_template": review_template,
        "limitations": [
            "Synthetic self-authored labels, not independently adjudicated gold.",
            "Exact source references verified; semantic answer truth requires human review.",
            ("Offline policy helpers do not establish authenticated HTTP/PostgreSQL isolation."),
            (
                "Imported generation provenance/latency is not independently "
                "verified or executed here."
            ),
        ],
    }


def apply_reviews(
    metrics: dict[str, Any],
    rows: list[dict[str, Any]],
    review: dict[str, Any],
    run_identity: str,
    bundle_sha: str | None,
) -> None:
    if (
        review.get("run_identity") != run_identity
        or review.get("response_bundle_sha256") != bundle_sha
        or bundle_sha is None
    ):
        raise ValueError("Reviews must bind the exact generated-response run")
    imported = {r["case_id"]: r for r in rows if r["generation_source"] != "not_generated"}
    eligible: dict[str, set[str]] = {
        "answer_correctness": set(imported),
        "citation_completeness": {
            cid for cid, r in imported.items() if r["response"]["status"] == "answered"
        },
        "groundedness": {
            cid for cid, r in imported.items() if r["response"]["status"] == "answered"
        },
        "appropriate_abstention_rate": {
            cid
            for cid, r in imported.items()
            if r["expected_action"] in {"abstain", "clarify", "resolve_conflict"}
        },
    }
    scores: dict[str, list[float]] = {name: [] for name in QUALITY_METRICS}
    seen = set()
    for item in review["reviews"]:
        cid = item["case_id"]
        if (
            cid not in imported
            or cid in seen
            or not re.fullmatch(r"[A-Za-z0-9_.-]{2,80}", item.get("reviewer_id") or "")
            or not item.get("rationale", "").strip()
        ):
            raise ValueError("Unique eligible case, reviewer pseudonym and rationale required")
        seen.add(cid)
        imported[cid]["human_review"] = {
            "reviewer_id": item["reviewer_id"],
            "rationale": item["rationale"],
            "scores": {name: item.get(name) for name in QUALITY_METRICS},
        }
        for name in QUALITY_METRICS:
            value = item.get(name)
            if value is None:
                continue
            if cid not in eligible[name]:
                raise ValueError("Quality metric is not applicable to this generated response")
            if name == "appropriate_abstention_rate":
                if type(value) is not bool:
                    raise ValueError("Abstention review requires boolean judgment")
                scores[name].append(float(value))
            else:
                if type(value) is not int or value not in (0, 1, 2):
                    raise ValueError("Quality rubric uses integer scores 0..2")
                scores[name].append(value / 2)
    for name, values in scores.items():
        if values:
            metrics[name] = {
                "status": "human_reviewed"
                if len(values) == len(eligible[name])
                else "partially_reviewed",
                "value": mean(values),
                "reviewed_cases": len(values),
                "eligible_imported_cases": len(eligible[name]),
                "scope": (
                    "Human rubric on operator-supplied responses; generation provenance unverified"
                ),
            }


def csv_cell(value: Any) -> str:
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def markdown_cell(value: Any) -> str:
    text = html.escape(str(value)).replace("\n", " ")
    return re.sub(r"([\\`*_{}\[\]()#+.!|])", r"\\\1", text)


def export(report: dict[str, Any], directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)

    def write(name: str, value: str) -> None:
        fd = os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            stream.write(value)

    write(
        "report.json",
        json.dumps(
            {k: v for k, v in report.items() if k not in {"generation_inputs", "review_template"}},
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
    )
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    ks = report["identity"]["ks"]
    header = [
        "case_id",
        "category",
        "question",
        "expected_answer",
        "actual_answer",
        "generation_source",
        "expected_action",
        "status",
        "retrieved_document_keys",
        "reference_ids",
        "source_references",
        "citation_correctness",
        "provenance_validity",
        "latency_p50_ms",
    ]
    header += list(QUALITY_METRICS)
    header += [f"{metric}@{k}" for k in ks for metric in ("recall", "precision")]
    writer.writerow(header)
    for row in report["cases"]:
        checks = row["citation_checks"]
        n = checks["citations"]
        values = [
            row["case_id"],
            row["category"],
            row["question"],
            row["expected_answer"],
            row["response"]["answer"],
            row["generation_source"],
            row["expected_action"],
            row["response"]["status"],
            json.dumps(row["retrieved_document_keys"]),
            json.dumps([r["id"] for r in row["references"]]),
            json.dumps(row["references"], ensure_ascii=False),
            checks["gold_relevant_valid"] / n if n else "Not applicable",
            checks["provenance_valid"] / n if n else "Not applicable",
            _percentile(row["latency_ms"], 0.5),
        ]
        ratings = row.get("human_review", {}).get("scores", {})
        values += [
            (float(ratings[name]) if name == "appropriate_abstention_rate" else ratings[name] / 2)
            if ratings.get(name) is not None
            else "Not measured"
            for name in QUALITY_METRICS
        ]
        values += [
            row["retrieval"][str(k)][metric]
            if row["retrieval"][str(k)][metric] is not None
            else "Not applicable"
            for k in ks
            for metric in ("recall", "precision")
        ]
        writer.writerow([csv_cell(v) for v in values])
    write("cases.csv", buf.getvalue())
    lines = [
        "# Compliance Copilot benchmark results",
        "",
        f"Split: **{report['identity']['split']}**; questions: {report['questions']}; "
        f"mode: {report['mode']}.",
        f"Run identity: `{report['run_identity']}`. External calls executed: **0**.",
        "",
        (
            "Precision uses K slots; recall requires complete annotated span "
            "coverage. Excerpt citation correctness is not claim entailment."
        ),
        "",
        "| K | Eligible cases | Macro recall | Macro precision |",
        "| --- | --- | --- | --- |",
    ]
    for k, value in report["metrics"]["retrieval_at_k"].items():
        lines.append(
            f"| {k} | {value['eligible_cases']} | "
            f"{value['macro_recall']} | {value['macro_precision']} |"
        )
    lines += ["", "| Metric | Result |", "| --- | --- |"]
    for name in (
        "citation_correctness",
        "citation_provenance_validity",
        *QUALITY_METRICS,
        "unsupported_evidence_abstention",
        "unauthorized_request_denial",
        "prompt_attack_blocking",
    ):
        metric = report["metrics"][name]
        value = metric["value"] if metric["value"] is not None else "Not measured / not applicable"
        lines.append(f"| {name} | {value} ({metric['status']}) |")
    lines += [
        "",
        "Local response latency (ms): `"
        + json.dumps(report["metrics"]["response_latency_ms"])
        + "`.",
        "",
        "## Per-question outcomes",
        "",
        "| Case | Category | Status | Question |",
        "| --- | --- | --- | --- |",
    ]
    lines += [
        "| "
        + " | ".join(
            markdown_cell(row[key]) if key != "response" else markdown_cell(row[key]["status"])
            for key in ("case_id", "category", "response", "question")
        )
        + " |"
        for row in report["cases"]
    ]
    lines += ["", "## Limitations", "", *["- " + item for item in report["limitations"]], ""]
    write("report.md", "\n".join(lines))
    write(
        "generation-inputs.jsonl",
        "\n".join(json.dumps(item, ensure_ascii=False) for item in report["generation_inputs"])
        + "\n",
    )
    write("review-template.json", json.dumps(report["review_template"], indent=2) + "\n")
    paths = (
        "report.json",
        "cases.csv",
        "report.md",
        "generation-inputs.jsonl",
        "review-template.json",
    )
    write(
        "manifest.json",
        json.dumps({name: sha((directory / name).read_bytes()) for name in paths}, indent=2) + "\n",
    )
