from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Control:
    code: str
    name: str
    objective: str
    risk: str
    action: str
    severity: str = "high"
    conclusion: str = "policy_violation"
    parameters: dict[str, Any] = field(default_factory=dict)
    version: int = 5
    classification: str = "Automated application / financial monitoring"
    operation: str = "detective"
    implementation: str = "Python Decimal rules over indexed PostgreSQL snapshot rows"
    evidence: str = "target ID, related IDs, observed values, policy parameters, source checksum"
    exceptions: str = "Missing required evidence: not_evaluated; corrupt input: fail run atomically"
    exposure: str = (
        "Gross affected invoice/expense value, deduplicated by economic obligation/currency"
    )

    def payload(self) -> dict[str, Any]:
        return asdict(self)


_ROWS: list[tuple[str, str, str, str, str, dict[str, Any]]] = [
    (
        "Duplicate invoice detection",
        "Pay each obligation once",
        "Duplicate invoice settlement",
        "Verify supplier reference and cancel duplicate",
        "pattern",
        {},
    ),
    (
        "Duplicate payment detection",
        "Settle each instruction once",
        "Duplicate disbursement",
        "Reconcile bank settlement and recover duplicate",
        "pattern",
        {},
    ),
    (
        "Missing purchase order detection",
        "Require documented procurement authority",
        "Unapproved purchasing",
        "Obtain approved PO or documented exception",
        "policy_violation",
        {},
    ),
    (
        "Invoice and purchase order amount mismatch",
        "Match invoice net goods to ordered value",
        "Overbilling",
        "Reconcile price and quantity with procurement",
        "policy_violation",
        {"amount_tolerance": "0.01"},
    ),
    (
        "Missing goods receipt",
        "Pay only received goods",
        "Payment for undelivered goods",
        "Obtain independent receipt evidence",
        "policy_violation",
        {},
    ),
    (
        "Three-way matching failure",
        "Match net, line prices and cumulative quantities to orders and receipts",
        "Overbilling or short delivery",
        "Resolve line differences and returns",
        "policy_violation",
        {"amount_tolerance": "0.01", "quantity_tolerance": "0.000001"},
    ),
    (
        "Unauthorized payment approval",
        "Verify release and active signatories. RC-019 checks invoice approval timing.",
        "Unauthorized disbursement",
        "Reperform authorization and investigate access",
        "policy_violation",
        {},
    ),
    (
        "Segregation-of-duties violation",
        "Separate initiation and approval",
        "Self-approved transactions",
        "Assign independent review and restrict conflicting duties",
        "policy_violation",
        {},
    ),
    (
        "Payment exceeding approval threshold",
        "Respect recorded delegated monetary authority",
        "Payments beyond mandate",
        "Obtain sufficient independent authority",
        "policy_violation",
        {},
    ),
    (
        "Split purchase order detection",
        "Identify potential avoidance of approval limits",
        "Fragmented purchasing bypass",
        "Review related orders together",
        "pattern",
        {"threshold": "10000", "window_days": 1},
    ),
    (
        "Payment to inactive vendors",
        "Pay only vendors active at execution",
        "Invalid supplier payments",
        "Review vendor history and settlement",
        "policy_violation",
        {},
    ),
    (
        "Shared vendor bank account detection",
        "Identify linked supplier destinations",
        "Related-party or diverted payments",
        "Validate beneficial ownership independently",
        "pattern",
        {},
    ),
    (
        "Employee and vendor bank account matches",
        "Identify employee supplier conflicts",
        "Undisclosed interests or diversion",
        "Investigate conflict and verify ownership",
        "pattern",
        {},
    ),
    (
        "Weekend transaction monitoring",
        "Review non-business-day payments",
        "Unusual payment timing",
        "Confirm business justification",
        "pattern",
        {"weekend_days": [5, 6]},
    ),
    (
        "After-hours payment monitoring",
        "Review payments outside approved UTC hours",
        "Unsupervised disbursement",
        "Verify operator and business justification",
        "pattern",
        {"start_hour": 8, "end_hour": 18},
    ),
    (
        "Missing mandatory business data",
        "Require usable invoice business attributes",
        "Incomplete audit trail",
        "Correct missing source information",
        "policy_violation",
        {"required_fields": ["invoice_number", "submitted_by_id", "vendor_id", "currency"]},
    ),
    (
        "Unapproved vendor bank account changes",
        "Use independently approved bank instructions",
        "Payment diversion",
        "Independently verify bank change before settlement",
        "policy_violation",
        {},
    ),
    (
        "Excessive employee expense claims",
        "Review high monthly expense accumulation",
        "Expense abuse",
        "Obtain receipts and manager justification",
        "pattern",
        {"monthly_limit": "5000"},
    ),
    (
        "Payment before invoice approval",
        "Require invoice approval before settlement",
        "Premature unauthorized payment",
        "Review release process and approval chronology",
        "policy_violation",
        {},
    ),
    (
        "Transactions performed by inactive users",
        "Review activity linked to inactive application accounts",
        "Stale account misuse",
        "Verify historical access and disable stale sessions",
        "pattern",
        {},
    ),
]
REGISTRY = {
    f"RC-{i:03}": Control(
        f"RC-{i:03}",
        name,
        objective,
        risk,
        action,
        severity=(
            "critical"
            if i in {7, 8, 17}
            else "medium"
            if i in {10, 12, 13, 14, 15, 18, 20}
            else "high"
        ),
        conclusion=conclusion,
        parameters=params,
    )
    for i, (name, objective, risk, action, conclusion, params) in enumerate(_ROWS, 1)
}
