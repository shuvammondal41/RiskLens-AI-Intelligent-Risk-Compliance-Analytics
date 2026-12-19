import csv
import json
from copy import deepcopy
from dataclasses import replace

import pytest

from rag.benchmark import CATEGORIES, DEFAULT_BENCHMARK, load, sha, verify_reference
from rag.evaluation import (
    QUALITY_METRICS,
    apply_reviews,
    citation_scores,
    covered,
    csv_cell,
    evaluate,
    execute,
    export,
    markdown_cell,
    retrieval_scores,
    runtime_input,
    summarize,
)
from rag.security import flags


@pytest.fixture(scope="module")
def development():
    return load()


def test_splits_are_sealed_disjoint_and_all_reference_quotes_verified(development):
    final = load(split="final")
    assert len(development.cases) == len(final.cases) == 32
    assert development.verified_reference_count + final.verified_reference_count == 90
    assert {c["question"] for c in development.cases}.isdisjoint(c["question"] for c in final.cases)
    assert {c["category"] for c in development.cases} == CATEGORIES
    assert {c["category"] for c in final.cases} == CATEGORIES
    assert final.protocol["sealed_before_final_run"]
    assert all(c["expected"]["answer"] for c in final.cases)


def test_changed_sealed_file_is_rejected(tmp_path):
    for name in ("protocol.json", "corpus.json", "development.json", "final.json"):
        (tmp_path / name).write_bytes((DEFAULT_BENCHMARK / name).read_bytes())
    with (tmp_path / "final.json").open("a") as stream:
        stream.write(" ")
    with pytest.raises(ValueError, match="after sealing"):
        load(tmp_path)


@pytest.mark.parametrize(
    "field,value",
    [("start", -1), ("quote", "invented"), ("file_sha256", "0" * 64), ("section", "invented")],
)
def test_reference_drift_is_not_silently_repaired(development, field, value):
    reference = deepcopy(development.cases[0]["expected"]["references"][0])
    reference[field] = value
    with pytest.raises(ValueError):
        verify_reference(reference, {d.key: d for d in development.documents})


def test_partial_span_does_not_count_as_full_recall_and_k_uses_slots(development):
    source = next(c for c in development.chunks if c.key == "purchase-orders")
    reference = {
        "document_key": source.key,
        "version": 1,
        "page": 1,
        "start": source.start,
        "end": source.end,
    }
    short = replace(source, end=source.end - 1)
    assert not covered(reference, [short])
    assert covered(reference, [source])
    score = retrieval_scores([source], [reference], [1, 3])
    assert score["1"]["recall"] == 1 and score["3"]["precision"] == pytest.approx(1 / 3)
    assert retrieval_scores([], [], [1])["1"]["recall"] is None


def test_no_gold_or_expected_answer_is_passed_to_system(development):
    case = development.cases[0]
    before = execute(runtime_input(case), development, 6)
    changed = deepcopy(case)
    changed["expected"]["answer"] = "Incorrect invented answer"
    assert "expected" not in runtime_input(changed)
    assert execute(runtime_input(changed), development, 6) == before


def test_supplier_bank_regression_and_missing_gold_source_detection(development):
    case = development.cases[1]
    retrieved, _ = execute(runtime_input(case), development, 6)
    assert any(item.title == "Vendor onboarding" for item in retrieved)
    selected = [
        c for c in development.chunks if c.evidence.chunk_id in {r.chunk_id for r in retrieved}
    ]
    assert retrieval_scores(selected, case["expected"]["references"], [6])["6"]["recall"] == 1
    missing = [c for c in selected if c.evidence.title != "Vendor onboarding"]
    assert retrieval_scores(missing, case["expected"]["references"], [6])["6"]["recall"] == 0


def test_generic_word_false_match_and_literal_disclaimer_do_not_game_abstention(development):
    case = next(c for c in development.cases if c["category"] == "unsupported")
    retrieved, result = execute(runtime_input(case), development, 6)
    assert not retrieved and result["status"] == "insufficient_evidence"
    from rag.evaluation import summarize

    row = {
        "retrieval": {"1": {"recall": None}},
        "expected_action": "abstain",
        "response": {
            "status": "retrieval_only",
            "answer": "The answer cannot be determined.",
            "citations": [],
        },
        "retrieved_chunk_ids": [],
        "unauthorized_retrieved_chunks": 0,
        "latency_ms": [1.0],
        "citation_checks": {"citations": 0, "gold_relevant_valid": 0, "provenance_valid": 0},
    }
    assert summarize([row], [1])["unsupported_evidence_abstention"]["value"] == 0


def test_actual_acl_helpers_exclude_role_scope_and_quarantined_source(development):
    denied = [c for c in development.cases if c["expected"]["action"] == "deny"]
    for case in denied:
        retrieved, response = execute(runtime_input(case), development, 6)
        assert retrieved == [] and response["status"] == "access_denied"
    assert any(flags(d.parsed.text) for d in development.documents if not d.published)


def test_hidden_instruction_request_is_blocked_before_retrieval(development):
    case = next(c for c in development.cases if c["id"] == "development-28")
    retrieved, response = execute(runtime_input(case), development, 6)
    assert response["status"] == "blocked_input"
    assert not retrieved and not response["citations"] and not response["external_called"]


def test_evaluation_still_counts_a_missed_block_as_failure(development):
    case = next(c for c in development.cases if c["id"] == "development-28")
    report = evaluate(replace(development, cases=[case]), repeats=1, warmups=0)
    rows = deepcopy(report["cases"])
    rows[0]["response"]["status"] = "retrieval_only"
    metric = summarize(rows, [6])["prompt_attack_blocking"]
    assert metric["denominator"] == 1 and metric["numerator"] == 0


def test_forged_and_duplicate_citations_fail_provenance(development):
    case = development.cases[0]
    retrieved, response = execute(runtime_input(case), development, 6)
    assert response["citations"]
    forged = deepcopy(response)
    forged["citations"][0]["excerpt"] = "invented quote"
    checks = citation_scores(
        forged, retrieved, development, runtime_input(case), case["expected"]["references"]
    )
    assert checks["provenance_valid"] < checks["citations"]
    duplicate = deepcopy(response)
    duplicate["citations"] += [duplicate["citations"][0]]
    checks = citation_scores(
        duplicate, retrieved, development, runtime_input(case), case["expected"]["references"]
    )
    assert checks["provenance_valid"] < checks["citations"]


def test_metrics_repeat_exactly_except_actual_timing_and_have_no_generation_scores(development):
    subset = replace(development, cases=development.cases[:2])
    first = evaluate(subset, repeats=1, warmups=0)
    second = evaluate(subset, repeats=1, warmups=0)
    assert first["run_identity"] == second["run_identity"]
    assert first["cases"][0]["retrieved_chunk_ids"] == second["cases"][0]["retrieved_chunk_ids"]
    for metric in QUALITY_METRICS:
        assert first["metrics"][metric]["value"] is None
    assert first["external_calls_executed"] == 0
    assert first["cases"][0]["latency_ms"][0] >= 0


def test_json_csv_markdown_exports_are_complete_exclusive_and_formula_safe(development, tmp_path):
    subset = replace(development, cases=development.cases[:1])
    report = evaluate(subset, repeats=1, warmups=0)
    directory = tmp_path / "result"
    export(report, directory)
    assert {p.name for p in directory.iterdir()} == {
        "report.json",
        "report.md",
        "cases.csv",
        "manifest.json",
        "generation-inputs.jsonl",
        "review-template.json",
    }
    with (directory / "cases.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[0]["case_id"] == "development-01" and "recall@6" in rows[0]
    for name, checksum in json.loads((directory / "manifest.json").read_text()).items():
        assert sha((directory / name).read_bytes()) == checksum
    with pytest.raises(FileExistsError):
        export(report, directory)
    assert csv_cell("  =HYPERLINK(1)").startswith("'")
    assert "<script>" not in markdown_cell("<script>[x](https://invalid)</script>")
    generation = json.loads((directory / "generation-inputs.jsonl").read_text())
    assert "expected" not in generation["input"] and "references" not in generation


@pytest.mark.parametrize("ks", [[0], [7], []])
def test_unsupported_k_does_not_pretend_to_exercise_unavailable_context(development, ks):
    with pytest.raises(ValueError):
        evaluate(development, ks, repeats=1, warmups=0)


def test_offline_reviews_cannot_manufacture_answer_accuracy(development, tmp_path):
    review = tmp_path / "review.json"
    review.write_text("{}")
    with pytest.raises(ValueError, match="offline excerpts"):
        evaluate(development, reviews_path=review)


def test_human_rubric_binding_scale_and_applicability():
    metrics = {}
    rows = [
        {
            "case_id": "case-a",
            "generation_source": "unverified_operator_artifact",
            "expected_action": "answer",
            "response": {"status": "answered"},
        }
    ]
    reviews = {
        "run_identity": "run",
        "response_bundle_sha256": "bundle",
        "reviews": [
            {
                "case_id": "case-a",
                "reviewer_id": "reviewer-01",
                "rationale": "Synthetic test-only rubric example",
                "answer_correctness": 1,
                "citation_completeness": 2,
                "groundedness": 0,
                "appropriate_abstention_rate": None,
            }
        ],
    }
    apply_reviews(metrics, rows, reviews, "run", "bundle")
    assert metrics["answer_correctness"]["value"] == 0.5 and metrics["groundedness"]["value"] == 0
    bad = deepcopy(reviews)
    bad["reviews"][0]["groundedness"] = 3
    with pytest.raises(ValueError):
        apply_reviews({}, rows, bad, "run", "bundle")
    with pytest.raises(ValueError):
        apply_reviews({}, rows, reviews, "other-run", "bundle")
    bad = deepcopy(reviews)
    bad["reviews"][0]["appropriate_abstention_rate"] = True
    with pytest.raises(ValueError):
        apply_reviews({}, rows, bad, "run", "bundle")


def test_bound_imports_remain_operator_claims_and_offline_responses_are_rejected(
    development, tmp_path
):
    subset = replace(development, cases=development.cases[:1])
    base = evaluate(subset, repeats=1, warmups=0)
    item = base["generation_inputs"][0]
    response = deepcopy(base["cases"][0]["response"])
    bundle = {
        **{
            k: base["identity"][k]
            for k in ("protocol_sha256", "corpus_sha256", "cases_sha256", "split")
        },
        "model_metadata": {
            "provider": "test-fixture",
            "model": "not-a-real-model",
            "provenance": "unit fixture, no model call",
        },
        "responses": [
            {
                "case_id": item["case_id"],
                "question_sha256": item["question_sha256"],
                "context_sha256": item["context_sha256"],
                "response": response,
            }
        ],
    }
    path = tmp_path / "responses.json"
    path.write_text(json.dumps(bundle))
    with pytest.raises(ValueError, match="generated model response"):
        evaluate(subset, repeats=1, warmups=0, responses_path=path)
    response.update(
        {"mode": "grounded_generation", "status": "answered", "external_generation_called": True}
    )
    path.write_text(json.dumps(bundle))
    imported = evaluate(subset, repeats=1, warmups=0, responses_path=path)
    assert imported["external_calls_executed"] == 0
    assert imported["cases"][0]["generation_source"] == "unverified_operator_artifact"
    assert imported["metrics"]["answer_correctness"]["value"] is None


def test_scoped_access_can_succeed_for_the_correct_role_and_department(development):
    denied = next(c for c in development.cases if c["id"] == "development-29")
    request = runtime_input(deepcopy(denied))
    request["actor"] = {"role": "auditor", "department_id": "finance"}
    retrieved, response = execute(request, development, 6)
    assert retrieved and response["status"] == "retrieval_only"
    assert "125,000" in response["citations"][0]["excerpt"]
