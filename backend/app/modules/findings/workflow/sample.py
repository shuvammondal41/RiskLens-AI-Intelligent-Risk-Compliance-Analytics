"Original synthetic sample plans plus executed domain lifecycle; no database write."

import argparse
import hashlib
import json
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from app.modules.findings.workflow import domain, files
from app.modules.risk.controls.engine import Scope, Snapshot, execute
from app.modules.risk.controls.registry import REGISTRY


def generate(seed: int = 42) -> dict[str, Any]:
    def identifier(key: str) -> str:
        return str(uuid5(NAMESPACE_URL, f"risklens:audit-sample:{seed}:{key}"))

    department = identifier("department")
    invoices: list[dict[str, Any]] = [
        {
            "id": identifier(f"invoice-{i}"),
            "department_id": department,
            "vendor_id": identifier("vendor"),
            "invoice_number": "INV-DUP" if i < 2 else "INV-NO-PO",
            "currency": "USD",
            "gross_amount": "100.0000",
            "invoice_date": date(2025, 1, 10),
            "status": "posted",
            "purchase_order_id": identifier("po") if i < 2 else None,
        }
        for i in range(3)
    ]
    source: dict[str, list[dict[str, Any]]] = {
        "invoices": invoices,
        "purchase_orders": [
            {
                "id": identifier("po"),
                "department_id": department,
                "ordered_at": datetime(2025, 1, 2, tzinfo=UTC),
                "status": "approved",
                "currency": "USD",
                "total_amount": "100.0000",
            }
        ],
    }
    scope = Scope(
        date(2025, 1, 1), date(2025, 1, 31), datetime(2025, 1, 31, 23, 59, tzinfo=UTC), department
    )
    results = execute(Snapshot(source, scope), ["RC-001", "RC-003"])
    engagements = []
    for index, result in enumerate(results):
        if not result.exceptions:
            raise AssertionError("Synthetic control should detect the original exception")
        rule = REGISTRY[result.code]
        exception = result.exceptions[0]
        engagements.append(
            {
                "id": identifier(f"engagement-{index}"),
                "code": f"SYN-AUD-{index + 1}",
                "title": f"Synthetic {rule.name} audit",
                "dataset_id": identifier("dataset"),
                "lead_id": identifier("creator"),
                "scope": f"Synthetic procure-to-pay / {rule.name}",
                "objectives": rule.objective,
                "department_id": department,
                "business_processes": ["procure_to_pay"],
                "period_start": "2025-01-01",
                "period_end": "2025-01-31",
                "status": "planned",
                "assigned_auditors": [identifier("creator"), identifier("reviewer")],
                "findings": [
                    {
                        "id": identifier(f"finding-{index}"),
                        "title": f"Draft: {rule.name}",
                        "condition": "Executed synthetic detection: "
                        + json.dumps(exception["details"], sort_keys=True),
                        "criteria": (
                            "Original illustrative P2P policy: retain procurement "
                            "authorization and check duplicate supplier references."
                        ),
                        "root_cause": (
                            "Synthetic scenario lacks the specified preventive review; "
                            "human confirmation required."
                        ),
                        "business_consequence": rule.risk,
                        "financial_exposure": "100.0000",
                        "exposure_currency": "USD",
                        "exposure_basis": (
                            "Illustrative single obligation; not proven loss; no sum "
                            "across overlapping detections."
                        ),
                        "risk_rating": rule.severity,
                        "recommendation": rule.action,
                        "control_owner_id": identifier("owner"),
                        "deadline": "2025-02-28",
                        "status": "draft",
                        "management_response": None,
                        "supporting_evidence": {
                            "control_id": result.code,
                            "detected_exception": exception,
                        },
                    }
                ],
            }
        )
    ctx = domain.Context(
        status="draft",
        actor_id=identifier("creator"),
        role="auditor",
        creator_id=identifier("creator"),
        owner_id=identifier("owner"),
        assigned_auditor=True,
        evidence_count=1,
        responses=1,
        tasks=1,
        contributors=frozenset({identifier("owner")}),
    )
    trace = ["draft"]
    ctx = replace(ctx, status=domain.transition(ctx, "submit"))
    trace.append(ctx.status)
    ctx = replace(
        ctx,
        actor_id=identifier("reviewer"),
        status=domain.transition(replace(ctx, actor_id=identifier("reviewer")), "approve"),
    )
    trace.append(ctx.status)
    ctx = replace(ctx, actor_id=identifier("owner"), role="analyst")
    ctx = replace(ctx, status=domain.transition(ctx, "start_remediation"))
    trace.append(ctx.status)
    remediation_bytes = (
        b"Synthetic remediation: independent duplicate review and approved PO evidence recorded.\n"
    )
    remediation = files.validate(remediation_bytes, "remediation.txt", "text/plain")
    domain.progress(
        "analyst", ctx.owner_id, ctx.owner_id, ctx.owner_id, ctx.status, "in_progress", 100, True
    )
    ctx = replace(ctx, submitted_tasks=1)
    ctx = replace(ctx, status=domain.transition(ctx, "request_validation"))
    trace.append(ctx.status)
    ctx = replace(ctx, actor_id=identifier("reviewer"), role="auditor")
    blocked = False
    try:
        domain.transition(ctx, "close")
    except ValueError:
        blocked = True
    if not blocked:
        raise AssertionError("Closure must be blocked before verification")
    domain.verify_task(ctx, ctx.owner_id, 100, True, True)
    validation = files.validate(
        b"Synthetic auditor independently verified the remediation against original evidence.\n",
        "verification.txt",
        "text/plain",
    )
    if not domain.validation_fresh(10, 9):
        raise AssertionError("Independent verification evidence must follow task verification")
    ctx = replace(ctx, verified_tasks=1, closure_evidence=True)
    ctx = replace(ctx, status=domain.transition(ctx, "close"))
    trace.append(ctx.status)
    return {
        "synthetic": True,
        "seed": seed,
        "not_loaded_to_database": True,
        "engagements": engagements,
        "detected_exceptions": {r.code: len(r.exceptions) for r in results},
        "domain_verification": {
            "scope": (
                "executed control and shared pure workflow/file guards; not PostgreSQL or HTTP"
            ),
            "trace": trace,
            "premature_closure_blocked": blocked,
            "remediation_attachment": remediation,
            "validation_attachment": validation,
            "management_response_fixture": {
                "author_id": ctx.owner_id,
                "text": (
                    "Synthetic control owner accepts responsibility for the "
                    "original illustrative remediation task."
                ),
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    tick = perf_counter()
    result = generate(args.seed)
    result["generation_and_domain_verification_seconds"] = perf_counter() - tick
    result["source_sha256"] = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [
            Path(__file__),
            Path(__file__).with_name("domain.py"),
            Path(__file__).with_name("files.py"),
            Path(__file__).parents[2] / "risk/controls/engine.py",
            Path(__file__).parents[2] / "risk/controls/registry.py",
        ]
    }
    with args.output.open("x") as output:
        json.dump(result, output, sort_keys=True, indent=2)
        output.write("\n")
    print(
        json.dumps(
            {
                "sample_engagements": len(result["engagements"]),
                "detected_exceptions": result["detected_exceptions"],
                "domain_trace": result["domain_verification"]["trace"],
                "seconds": result["generation_and_domain_verification_seconds"],
            }
        )
    )


if __name__ == "__main__":
    main()
