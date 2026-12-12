import csv
import json
import os
import platform
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from time import perf_counter

import pytest

from data_generation.config import MASTER_SCENARIOS, SCENARIOS, Config
from data_generation.engine import generate, money
from data_generation.output import write_dataset, write_json
from data_generation.validation import FEATURE_COLUMNS, invoice_features, validate


def test_financial_workflows_reproduce_with_controlled_names(
    names_stub, small_config: Config
) -> None:
    first, second = generate(small_config), generate(small_config)
    assert first.tables == second.tables
    assert first.labels == second.labels == []
    assert first.budgets == second.budgets
    assert validate(first)["valid"]
    assert len(first.tables["invoices"]) == 128
    assert len(first.tables["vendors"]) == 8
    assert len(first.tables["employees"]) == 12
    assert len(first.tables["departments"]) == 2
    assert first.tables["expense_claims"]


def test_different_seed_changes_data(names_stub, small_config: Config) -> None:
    assert generate(small_config).tables != generate(replace(small_config, seed=43)).tables


@pytest.mark.parametrize("kind", SCENARIOS)
def test_each_injection_is_structurally_valid_and_observable(
    names_stub, small_config: Config, kind: str
) -> None:
    rate = 0.25 if kind in MASTER_SCENARIOS else 0.05
    config = replace(small_config, anomaly_rates={kind: rate})
    data = generate(config)
    report = validate(data)
    assert report["valid"], report["errors"]
    assert report["injection_case_counts"][kind] == config.count(kind)
    assert {row["scenario"] for row in data.labels} == {kind}
    flows = [
        flow
        for flow in data.workflows
        if any(
            label["entity_id"] == flow["invoice"]["id"] and label["entity_table"] == "invoices"
            for label in data.labels
        )
    ]
    assert flows
    if kind == "duplicate_invoices":
        keys = [
            (row["vendor_id"], row["invoice_number"], row["gross_amount"])
            for row in data.tables["invoices"]
        ]
        assert len(keys) > len(set(keys))
    elif kind == "duplicate_payments":
        assert all(
            len(flow["payments"]) == 2
            and flow["payments"][0]["payment_reference"] == flow["payments"][1]["payment_reference"]
            for flow in flows
        )
    elif kind == "missing_purchase_orders":
        assert all(flow["invoice"]["purchase_order_id"] is None for flow in flows)
    elif kind == "missing_goods_receipts":
        po_ids = {flow["po"]["id"] for flow in flows}
        assert not any(row["purchase_order_id"] in po_ids for row in data.tables["goods_receipts"])
    elif kind == "invoice_amount_mismatches":
        assert all(flow["invoice"]["net_amount"] != flow["line"]["line_amount"] for flow in flows)
    elif kind == "unauthorized_approvals":
        active = {row["id"]: row["is_active"] for row in data.tables["employees"]}
        assert all(not active[flow["approval"]["actor_id"]] for flow in flows)
    elif kind == "segregation_of_duties":
        assert all(
            flow["approval"]["actor_id"] == flow["invoice"]["submitted_by_id"] for flow in flows
        )
    elif kind == "approval_threshold_violations":
        assert all(
            flow["approval"]["authority_amount"] < flow["invoice"]["gross_amount"] for flow in flows
        )
    elif kind == "split_purchases":
        assert all(flow["po"]["total_amount"] == Decimal("6000.0000") for flow in flows)
        assert len(flows) == 2 * config.count(kind)
    elif kind == "inactive_vendors":
        inactive = {row["id"] for row in data.tables["vendors"] if row["status"] == "inactive"}
        assert all(flow["invoice"]["vendor_id"] in inactive for flow in flows)
    elif kind == "shared_bank_accounts":
        tokens = [row["account_token"] for row in data.tables["vendor_bank_account_history"]]
        assert len(tokens) > len(set(tokens))
    elif kind == "suspicious_amounts":
        assert all(flow["invoice"]["gross_amount"] == Decimal("9999999.9900") for flow in flows)
    elif kind == "weekend_payments":
        assert all(flow["payments"][0]["executed_at"].weekday() == 5 for flow in flows)
    elif kind == "after_hours_payments":
        assert all(flow["payments"][0]["executed_at"].hour == 23 for flow in flows)
    elif kind == "unapproved_bank_changes":
        banks = {row["id"]: row for row in data.tables["vendor_bank_account_history"]}
        assert all(
            banks[flow["payments"][0]["bank_account_history_id"]]["approved_at"] is None
            for flow in flows
        )
    elif kind == "payments_before_approval":
        assert all(
            flow["payments"][0]["executed_at"] < flow["approval"]["decided_at"] for flow in flows
        )


def test_combined_anomalies_and_feature_isolation(names_stub, small_config: Config) -> None:
    data = generate(replace(small_config, anomaly_rate=0.8))
    assert validate(data)["valid"]
    features = invoice_features(data)
    assert tuple(features.columns) == FEATURE_COLUMNS
    before = features.copy(deep=True)
    data.labels.append({"secret_evaluation_only": True})
    assert invoice_features(data).equals(before)
    assert not any("label" in column or "scenario" in column for column in features.columns)


@pytest.mark.parametrize("output_format", ["csv", "jsonl"])
def test_exports_have_reproducible_hashes_and_separate_labels(
    names_stub, small_config: Config, tmp_path: Path, output_format: str
) -> None:
    data = generate(replace(small_config, anomaly_rates={"duplicate_payments": 0.1}))
    first = write_dataset(data, tmp_path / "one", output_format)
    second = write_dataset(data, tmp_path / "two", output_format)
    assert first == second
    for path in (tmp_path / "one/operational").iterdir():
        assert '"scenario"' not in path.read_text()
    labels = [
        json.loads(line)
        for line in (tmp_path / "one/ground_truth/labels.jsonl").read_text().splitlines()
    ]
    assert labels == data.labels
    with pytest.raises(FileExistsError):
        write_dataset(data, tmp_path / "one", output_format)


def test_validator_rejects_orphans_bad_amounts_and_label_leaks(
    names_stub, small_config: Config
) -> None:
    data = generate(small_config)
    data.tables["invoices"][0]["vendor_id"] = "nonexistent"
    assert not validate(data)["valid"]
    data = generate(small_config)
    data.tables["invoices"][0]["gross_amount"] = float("nan")
    assert not validate(data)["valid"]
    data = generate(small_config)
    data.tables["invoices"][0]["is_anomaly"] = True
    assert not validate(data)["valid"]


def test_decimal_money_does_not_accept_float_cents() -> None:
    assert money(12345) == Decimal("123.4500")
    with pytest.raises(ValueError):
        money(1.5)


def test_real_faker_provider_reproducibility(small_config: Config) -> None:
    pytest.importorskip(
        "faker", reason="Real Faker unavailable; name-stub tests are not provider verification"
    )
    assert generate(small_config).tables == generate(small_config).tables


@pytest.mark.skipif(
    os.getenv("RUN_GENERATOR_BENCHMARK") != "1",
    reason="Opt-in 100k scale/export test with stubbed display names",
)
def test_default_scale_with_controlled_names(names_stub) -> None:
    config = Config()
    start = perf_counter()
    data = generate(config)
    generation_seconds = perf_counter() - start
    start = perf_counter()
    report = validate(data)
    validation_seconds = perf_counter() - start
    assert report["valid"], report["errors"]
    assert report["invoice_headers"] == 100_000
    assert set(report["injection_case_counts"]) == set(SCENARIOS)
    output = Path("data/processed") / f"controlled-names-{data.id}"
    start = perf_counter()
    export = write_dataset(data, output, "csv")
    export_seconds = perf_counter() - start
    with (output / "operational/invoices.csv").open() as source:
        assert sum(1 for _ in csv.DictReader(source)) == 100_000
    metadata = {
        "synthetic": True,
        "verification_mode": "controlled_names_stub",
        "real_faker_verified": False,
        "default_cli_verified": False,
        "disclaimer": "Test names are stubbed; financial generation uses real NumPy/Pandas. "
        "Not a real client.",
        "dataset_id": data.id,
        "config": config.payload(),
        "config_hash": config.config_hash(),
        "generation_seconds": generation_seconds,
        "validation_seconds": validation_seconds,
        "export_seconds": export_seconds,
        "export": export,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "database": {"status": "not_measured", "load_seconds": None, "row_counts": None},
    }
    write_json(output / "metadata.json", metadata)
    write_json(output / "validation_report.json", report)
    (output / ".incomplete").unlink()
    artifact = Path("reports/generated")
    artifact.mkdir(parents=True, exist_ok=True)
    write_json(
        artifact / "generator-controlled-benchmark.json",
        metadata | {"validation": report, "output": str(output)},
    )
    print(
        json.dumps(
            {
                "mode": "controlled_names_stub",
                "invoice_headers": 100_000,
                "generation_seconds": generation_seconds,
                "validation_seconds": validation_seconds,
                "export_seconds": export_seconds,
                "output": str(output),
            },
            sort_keys=True,
        )
    )
