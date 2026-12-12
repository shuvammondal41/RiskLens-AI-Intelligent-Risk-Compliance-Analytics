import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from datetime import date
from importlib.metadata import version
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

SCENARIOS = (
    "duplicate_invoices",
    "duplicate_payments",
    "missing_purchase_orders",
    "missing_goods_receipts",
    "invoice_amount_mismatches",
    "unauthorized_approvals",
    "segregation_of_duties",
    "approval_threshold_violations",
    "split_purchases",
    "inactive_vendors",
    "shared_bank_accounts",
    "suspicious_amounts",
    "weekend_payments",
    "after_hours_payments",
    "unapproved_bank_changes",
    "payments_before_approval",
)
MASTER_SCENARIOS = {"inactive_vendors", "shared_bank_accounts"}
PAIRED_SCENARIOS = {"duplicate_invoices", "split_purchases"}


@dataclass(frozen=True)
class Config:
    seed: int = 42
    transactions: int = 100_000
    vendors: int = 500
    employees: int = 1_000
    departments: int = 10
    start: date = date(2025, 1, 1)
    end: date = date(2025, 12, 31)
    anomaly_rate: float = 0.05
    anomaly_rates: dict[str, float] = field(default_factory=dict)
    currency: str = "USD"

    def __post_init__(self) -> None:
        if not 0 <= self.seed < 2**63:
            raise ValueError("Seed must fit a nonnegative PostgreSQL BIGINT")
        if self.transactions < 1 or self.vendors < 2 or self.departments < 1:
            raise ValueError("Need positive transactions/departments and at least two vendors")
        if self.employees < 4 * self.departments:
            raise ValueError(
                "Need at least four employees per department for independent workflows"
            )
        if (self.end - self.start).days < 30:
            raise ValueError("Date range must span at least 31 inclusive days")
        if (
            len(self.currency) != 3
            or not self.currency.isascii()
            or not self.currency.isupper()
            or not self.currency.isalpha()
        ):
            raise ValueError("Currency must contain three uppercase ASCII letters")
        if set(self.anomaly_rates) - set(SCENARIOS):
            raise ValueError("Unknown anomaly-rate name")
        if (
            isinstance(self.anomaly_rate, bool)
            or not math.isfinite(self.anomaly_rate)
            or not 0 <= self.anomaly_rate <= 1
        ):
            raise ValueError("Anomaly rate must be finite and between 0 and 1")
        if any(
            isinstance(rate, bool) or not math.isfinite(rate) or not 0 <= rate <= 1
            for rate in self.anomaly_rates.values()
        ):
            raise ValueError("Per-scenario rates must be finite and between 0 and 1")
        if (
            sum(
                self.count(kind) * (2 if kind in PAIRED_SCENARIOS else 1)
                for kind in SCENARIOS
                if kind not in MASTER_SCENARIOS
            )
            > self.transactions
        ):
            raise ValueError("Anomaly rates require more disjoint workflow slots than available")

    def rate(self, kind: str) -> float:
        return self.anomaly_rates.get(kind, self.anomaly_rate / len(SCENARIOS))

    def count(self, kind: str) -> int:
        population = self.vendors if kind in MASTER_SCENARIOS else self.transactions
        count = math.floor(population * self.rate(kind))
        return min(count, self.vendors // 2) if kind == "shared_bank_accounts" else count

    def payload(self) -> dict:
        from data_generation import VERSION

        source_hash = hashlib.sha256()
        for path in sorted(Path(__file__).parent.glob("*.py")):
            source_hash.update(path.name.encode())
            source_hash.update(path.read_bytes())
        return asdict(self) | {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "generator_version": VERSION,
            "generator_code_sha256": source_hash.hexdigest(),
            "libraries": {name: version(name) for name in ("numpy", "pandas", "Faker")},
        }

    def config_hash(self) -> str:
        return hashlib.sha256(json.dumps(self.payload(), sort_keys=True).encode()).hexdigest()

    def dataset_id(self) -> UUID:
        return uuid5(NAMESPACE_URL, f"risklens-synthetic:{self.config_hash()}")
