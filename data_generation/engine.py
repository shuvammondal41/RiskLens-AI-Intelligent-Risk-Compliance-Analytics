from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from numbers import Integral
from uuid import UUID, uuid5

import numpy as np
import pandas as pd

from data_generation.config import Config

TABLE_ORDER = (
    "departments",
    "employees",
    "employee_identity_events",
    "vendors",
    "vendor_status_events",
    "vendor_bank_account_history",
    "purchase_orders",
    "purchase_order_items",
    "goods_receipts",
    "goods_receipt_items",
    "invoices",
    "invoice_items",
    "payments",
    "payment_allocations",
    "expense_claims",
    "approval_records",
)
OPTIONAL = {
    "employees": {"user_id": None},
    "vendor_bank_account_history": {
        "valid_to": None,
        "changed_by_id": None,
        "approved_by_id": None,
        "approved_at": None,
    },
    "invoices": {"purchase_order_id": None, "submitted_by_id": None},
    "payments": {"bank_account_history_id": None, "created_by_id": None},
    "approval_records": {
        key: None
        for key in (
            "vendor_id",
            "bank_account_history_id",
            "purchase_order_id",
            "invoice_id",
            "payment_id",
            "expense_claim_id",
            "actor_id",
            "decided_at",
            "authority_amount",
            "currency",
        )
    },
}


def money(cents: int) -> Decimal:
    if not isinstance(cents, Integral) or isinstance(cents, bool):
        raise ValueError("Money conversion requires integer cents")
    return (Decimal(int(cents)) / 100).quantize(Decimal("0.0001"))


def at(day: date, hour: int = 11, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=UTC)


def business_day(day: date, days: int) -> date:
    return (pd.Timestamp(day) + pd.offsets.BDay(days)).date()


@dataclass
class Dataset:
    config: Config
    tables: dict[str, list[dict]] = field(
        default_factory=lambda: {name: [] for name in TABLE_ORDER}
    )
    labels: list[dict] = field(default_factory=list)
    budgets: list[dict] = field(default_factory=list)
    workflows: list[dict] = field(default_factory=list, repr=False)
    managers: dict[str, str] = field(default_factory=dict, repr=False)
    _label_keys: set[tuple] = field(default_factory=set, repr=False)

    @property
    def id(self) -> str:
        if not hasattr(self, "_id"):
            self._id = str(self.config.dataset_id())
        return self._id

    def emit(self, table: str, **values) -> dict:
        ordinal = len(self.tables[table])
        stamp = at(self.config.end, 23, 59)
        row = OPTIONAL.get(table, {}) | {
            "id": str(uuid5(UUID(self.id), f"{table}:{ordinal}")),
            "created_at": stamp,
            "updated_at": stamp,
        }
        if table != "departments":
            row |= {"dataset_id": self.id, "source_record_id": str(ordinal)}
        row |= values
        self.tables[table].append(row)
        return row

    def label(self, table: str, row: dict, kind: str, group: str) -> None:
        key = (table, row["id"], kind)
        if key not in self._label_keys:
            self._label_keys.add(key)
            self.labels.append(
                {
                    "dataset_id": self.id,
                    "entity_table": table,
                    "entity_id": row["id"],
                    "scenario": kind,
                    "group_id": group,
                }
            )

    def approve(self, target: str, row: dict, actor: dict, stamp: datetime) -> dict:
        return self.emit(
            "approval_records",
            **{target: row["id"]},
            actor_id=actor["id"],
            decision="approved",
            decided_at=stamp,
            authority_amount=actor["approval_limit"],
            currency=self.config.currency,
        )


def add_access_evidence(data: Dataset) -> None:
    """Synthetic payroll references and source-system access, never application users."""
    config = data.config
    employees = data.tables["employees"]
    for i, employee in enumerate(employees):
        employee["bank_account_token"] = f"synthetic-{uuid5(UUID(data.id), f'payroll:{i}')}"
        key = f"source-{uuid5(UUID(data.id), f'identity:{i}')}"

        def event(when: datetime, active: bool, employee=employee, key=key) -> None:
            data.emit(
                "employee_identity_events",
                employee_id=employee["id"],
                identity_ref=key,
                effective_at=when,
                is_active=active,
            )

        event(at(config.start - timedelta(days=365), 0), employee["is_active"])
        # Independent source account suspension and reinstatement during the reporting period.
        if config.anomaly_rate and i == config.departments:
            event(at(config.start + (config.end - config.start) // 3, 0), False)
            event(at(config.start + (config.end - config.start) * 2 // 3, 0), True)
    if config.anomaly_rate:
        first = data.tables["invoices"][0]["vendor_id"]
        bank = next(
            b
            for b in data.tables["vendor_bank_account_history"]
            if b["vendor_id"] == first and b["valid_to"] is None
        )
        employees[0]["bank_account_token"] = bank["account_token"]
        # Preserve the immutable source key while exercising the missing-business-key control.
        count = int(config.transactions * config.anomaly_rate / 100)
        labelled = {row["entity_id"] for row in data.labels}
        for invoice in data.tables["invoices"]:
            if not count:
                break
            if invoice["id"] not in labelled:
                invoice["invoice_number"] = " "
                count -= 1


def generate(config: Config) -> Dataset:
    """Generate source facts; all authoritative amount arithmetic uses integer cents/Decimal."""
    from faker import Faker

    rng = np.random.default_rng(config.seed)
    fake = Faker("en_US")
    fake.seed_instance(config.seed)
    data = Dataset(config)
    # Budget/share draws are synthetic example policy, not real company parameters.
    budgets = rng.integers(500_000_000, 5_000_000_000, size=config.departments)
    shares = budgets / budgets.sum()
    for i in range(config.departments):
        dept = data.emit(
            "departments",
            code=f"SYN-{data.id[:12]}-{i:03}",
            name=f"Synthetic {fake.bs().title()} {i + 1}",
            is_active=True,
        )
        data.budgets.append(
            {
                "department_id": dept["id"],
                "annual_budget": str(money(budgets[i])),
                "currency": config.currency,
            }
        )
    for i in range(config.employees):
        d = i % config.departments
        rank = i // config.departments
        if i == 0 or rank == 2:
            limit = 100_000_000
        elif rank == 0:
            limit = 250_000 if d % 2 else 1_000_000
        elif rank == 1:
            limit = 10_000
        else:
            limit = (1_000, 5_000, 10_000, 25_000, 50_000)[rank % 5]
        employee = data.emit(
            "employees",
            employee_number=f"EMP-{i:06}",
            department_id=data.tables["departments"][d]["id"],
            name=fake.name(),
            approval_limit=Decimal(limit).quantize(Decimal("0.0001")),
            currency=config.currency,
            is_active=rank != 2,
        )
        if rank == 0:
            data.managers[employee["department_id"]] = employee["id"]
    master_time = at(config.start - timedelta(days=180), 9)
    for i in range(config.vendors):
        vendor = data.emit(
            "vendors",
            vendor_number=f"VEN-{i:05}",
            name=f"Synthetic {fake.company()}",
            tax_identifier=f"SYN-TAX-{i:09}",
            onboarded_at=master_time,
            status="active",
        )
        data.emit(
            "vendor_status_events",
            vendor_id=vendor["id"],
            status="active",
            effective_at=master_time,
            actor_id=data.tables["employees"][0]["id"],
        )
        bank = data.emit(
            "vendor_bank_account_history",
            vendor_id=vendor["id"],
            account_token=f"synthetic-{uuid5(UUID(data.id), f'bank:{i}')}",
            valid_from=master_time,
            changed_by_id=data.tables["employees"][config.departments]["id"],
            approved_by_id=data.tables["employees"][0]["id"],
            approved_at=master_time,
        )
        data.approve("vendor_id", vendor, data.tables["employees"][0], master_time)
        data.approve("bank_account_history_id", bank, data.tables["employees"][0], master_time)
    vendor_shares = rng.lognormal(0, 1.5, config.vendors)
    vendor_choices = rng.choice(
        config.vendors, config.transactions, p=vendor_shares / vendor_shares.sum()
    )
    dept_choices = rng.choice(config.departments, config.transactions, p=shares)
    days = pd.bdate_range(config.start + timedelta(days=8), config.end - timedelta(days=8))
    season = np.array([1.0, 0.85, 1.1, 0.95, 1.0, 1.15, 0.85, 0.9, 1.2, 1.05, 1.3, 1.8])
    weights = season[days.month - 1]
    chosen_days = rng.choice(len(days), config.transactions, p=weights / weights.sum())
    # Round sampled cents to integers before Decimal ledger arithmetic.
    amounts = np.clip(
        np.rint(rng.lognormal(np.log(120_000), 1.2, config.transactions)), 2500, 20_000_000
    ).astype(np.int64)
    employees = {row["id"]: row for row in data.tables["employees"]}
    requesters = {
        dept["id"]: [
            row
            for row in data.tables["employees"]
            if row["department_id"] == dept["id"]
            and row["is_active"]
            and row["id"] != data.managers[dept["id"]]
        ]
        for dept in data.tables["departments"]
    }
    for i in range(config.transactions):
        dept = data.tables["departments"][int(dept_choices[i])]
        vendor_index = int(vendor_choices[i])
        vendor = data.tables["vendors"][vendor_index]
        bank = data.tables["vendor_bank_account_history"][vendor_index]
        requester = requesters[dept["id"]][int(rng.integers(len(requesters[dept["id"]])))]
        manager = employees[data.managers[dept["id"]]]
        day = days[int(chosen_days[i])].date()
        amount = money(amounts[i])
        po_day = business_day(day, -4)
        po = data.emit(
            "purchase_orders",
            order_number=f"PO-{i:08}",
            vendor_id=vendor["id"],
            requester_id=requester["id"],
            department_id=dept["id"],
            ordered_at=at(po_day, 9),
            currency=config.currency,
            total_amount=amount,
            status="approved",
        )
        # shortcut: one goods line per invoice/PO, expand for multi-line controls.
        quantity = Decimal(int(rng.integers(1, 20)))
        # Preserve exact line arithmetic: choose unit price then compute the recorded amount.
        unit_price = (amount / quantity).quantize(Decimal("0.01"))
        amount = (unit_price * quantity).quantize(Decimal("0.0001"))
        po["total_amount"] = amount
        po_line = data.emit(
            "purchase_order_items",
            purchase_order_id=po["id"],
            line_number=1,
            description="Synthetic office goods",
            quantity=quantity,
            unit_price=unit_price,
            line_amount=amount,
        )
        po_approval = data.approve("purchase_order_id", po, manager, at(po_day, 10))
        receipts, receipt_items = [], []
        parts = [quantity] if quantity < 2 or rng.random() > 0.2 else [Decimal(1), quantity - 1]
        for part_index, part in enumerate(parts):
            receipt = data.emit(
                "goods_receipts",
                receipt_number=f"GR-{i:08}-{part_index}",
                purchase_order_id=po["id"],
                received_by_id=requester["id"],
                received_at=at(business_day(day, -2 + part_index), 14),
                kind="receipt",
            )
            receipts.append(receipt)
            receipt_items.append(
                data.emit(
                    "goods_receipt_items",
                    goods_receipt_id=receipt["id"],
                    purchase_order_item_id=po_line["id"],
                    line_number=1,
                    quantity=part,
                )
            )
        invoice = data.emit(
            "invoices",
            vendor_id=vendor["id"],
            purchase_order_id=po["id"],
            submitted_by_id=requester["id"],
            department_id=dept["id"],
            invoice_number=f"INV-{i:08}",
            invoice_date=day,
            due_date=day + timedelta(days=int(rng.choice([30, 45, 60], p=[0.7, 0.2, 0.1]))),
            currency=config.currency,
            net_amount=amount,
            tax_amount=money(0),
            freight_amount=money(0),
            gross_amount=amount,
            status="posted",
        )
        line = data.emit(
            "invoice_items",
            invoice_id=invoice["id"],
            purchase_order_item_id=po_line["id"],
            line_number=1,
            description="Synthetic office goods",
            quantity=quantity,
            unit_price=unit_price,
            line_amount=amount,
        )
        approval = data.approve("invoice_id", invoice, manager, at(day, 13))
        workflow = {
            "invoice": invoice,
            "line": line,
            "po": po,
            "po_line": po_line,
            "po_approval": po_approval,
            "receipts": receipts,
            "receipt_items": receipt_items,
            "approval": approval,
            "bank": bank,
            "payments": [],
            "allocations": [],
            "payment_approvals": [],
        }
        data.workflows.append(workflow)
        pay_day = business_day(day, int(rng.integers(2, 16)))
        if pay_day <= config.end and rng.random() < 0.9:
            paid = amount if rng.random() < 0.9 else (amount / 2).quantize(Decimal("0.0001"))
            add_payment(data, workflow, paid, at(pay_day, 15), manager)
    for i in range(config.transactions // 10):
        flow = data.workflows[int(rng.integers(config.transactions))]
        claim = data.emit(
            "expense_claims",
            employee_id=flow["invoice"]["submitted_by_id"],
            department_id=flow["invoice"]["department_id"],
            vendor_id=flow["invoice"]["vendor_id"],
            claim_number=f"EXP-{i:08}",
            expense_date=flow["invoice"]["invoice_date"],
            submitted_at=at(business_day(flow["invoice"]["invoice_date"], 1), 10),
            description="Synthetic employee business expense",
            amount=money(rng.integers(1500, 250_000)),
            currency=config.currency,
            status="approved",
        )
        manager = employees[data.managers[claim["department_id"]]]
        data.approve("expense_claim_id", claim, manager, claim["submitted_at"] + timedelta(hours=2))
    from data_generation.scenarios import inject

    inject(data, rng)
    add_access_evidence(data)
    data.labels.sort(
        key=lambda label: (label["entity_table"], label["entity_id"], label["scenario"])
    )
    return data


def add_payment(data: Dataset, flow: dict, amount: Decimal, stamp: datetime, manager: dict) -> dict:
    invoice = flow["invoice"]
    payment = data.emit(
        "payments",
        payment_reference=f"PAY-{len(data.tables['payments']):08}",
        vendor_id=invoice["vendor_id"],
        bank_account_history_id=flow["bank"]["id"],
        account_token=flow["bank"]["account_token"],
        created_by_id=invoice["submitted_by_id"],
        executed_at=stamp,
        amount=amount,
        currency=data.config.currency,
        status="executed",
    )
    allocation = data.emit(
        "payment_allocations", payment_id=payment["id"], invoice_id=invoice["id"], amount=amount
    )
    approval = data.approve("payment_id", payment, manager, stamp - timedelta(minutes=30))
    flow["payments"].append(payment)
    flow["allocations"].append(allocation)
    flow["payment_approvals"].append(approval)
    return payment
