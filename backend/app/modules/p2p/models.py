from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import (
    ApprovalDecision,
    ClaimStatus,
    InvoiceStatus,
    OrderStatus,
    PaymentStatus,
    ReceiptKind,
    VendorStatus,
)
from app.core.model import Record, sql_enum

if TYPE_CHECKING:
    from app.modules.identity.models import Department, User
    from app.modules.system.models import DatasetGenerationRun


class Employee(Record, Base):
    """Snapshot employees and authority limits, distinct from application users."""

    __tablename__ = "employees"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_employees_01"),
        UniqueConstraint("dataset_id", "employee_number", name="uq_employees_02"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_employees_03"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_employees_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["department_id"], ["departments.id"], name="fk_employees_02", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_employees_03", ondelete="RESTRICT"
        ),
        CheckConstraint(
            "approval_limit > '-Infinity'::numeric AND approval_limit < 'Infinity'::numeric",
            name="finite_approval_limit",
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        Index("ix_employees_01", "dataset_id"),
        Index("ix_employees_02", "department_id"),
        Index("ix_employees_03", "user_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    bank_account_token: Mapped[str | None] = mapped_column(String(160))
    employee_number: Mapped[str] = mapped_column(String(80))
    department_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    name: Mapped[str] = mapped_column(String(160))
    approval_limit: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))
    currency: Mapped[str] = mapped_column(String(3))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), default=True)

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [Employee.dataset_id]
    )
    department: Mapped[Department] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [Employee.department_id]
    )
    user: Mapped[User | None] = relationship(
        "User", viewonly=True, foreign_keys=lambda: [Employee.user_id]
    )


class EmployeeIdentityEvent(Record, Base):
    """Source access timeline. A reference grants no application permissions."""

    __tablename__ = "employee_identity_events"
    __table_args__ = (
        Index(
            "ix_identity_asof",
            "dataset_id",
            "employee_id",
            text("effective_at DESC"),
            postgresql_include=["is_active"],
        ),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_identity_source"),
        UniqueConstraint("dataset_id", "employee_id", "effective_at", name="uq_identity_event"),
        ForeignKeyConstraint(
            ["dataset_id", "employee_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_identity_employee",
            ondelete="RESTRICT",
        ),
        CheckConstraint("btrim(identity_ref) <> ''", name="identity_reference"),
    )
    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    employee_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    identity_ref: Mapped[str] = mapped_column(String(160))
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean)
    employee: Mapped[Employee] = relationship("Employee", viewonly=True)


class Vendor(Record, Base):
    """Vendor identities; tax identifiers and names need not be unique."""

    __tablename__ = "vendors"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_vendors_01"),
        UniqueConstraint("dataset_id", "vendor_number", name="uq_vendors_02"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_vendors_03"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_vendors_01",
            ondelete="RESTRICT",
        ),
        Index("ix_vendors_01", "dataset_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    vendor_number: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(200))
    tax_identifier: Mapped[str | None] = mapped_column(String(80))
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[VendorStatus] = mapped_column(
        sql_enum(VendorStatus, "status"),
        server_default=text("'pending'"),
        default=VendorStatus.PENDING,
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [Vendor.dataset_id]
    )


class VendorStatusEvent(Record, Base):
    """Effective-dated vendor states for historical payment controls."""

    __tablename__ = "vendor_status_events"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_vendor_status_events_01"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_vendor_status_events_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_vendor_status_events_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "vendor_id"],
            ["vendors.dataset_id", "vendors.id"],
            name="fk_vendor_status_events_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "actor_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_vendor_status_events_03",
            ondelete="RESTRICT",
        ),
        Index("ix_vendor_status_events_01", "dataset_id"),
        Index("ix_vendor_status_events_02", "dataset_id", "vendor_id"),
        Index("ix_vendor_status_events_03", "dataset_id", "actor_id"),
        Index("ix_vendor_status_events_04", "dataset_id", "vendor_id", "effective_at"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    vendor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    status: Mapped[VendorStatus] = mapped_column(sql_enum(VendorStatus, "status"))
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [VendorStatusEvent.dataset_id]
    )
    vendor: Mapped[Vendor] = relationship(
        "Vendor",
        viewonly=True,
        foreign_keys=lambda: [VendorStatusEvent.dataset_id, VendorStatusEvent.vendor_id],
    )
    actor: Mapped[Employee | None] = relationship(
        "Employee",
        viewonly=True,
        foreign_keys=lambda: [VendorStatusEvent.dataset_id, VendorStatusEvent.actor_id],
    )


class VendorBankAccountHistory(Record, Base):
    """Effective-dated synthetic bank destinations and approval evidence."""

    __tablename__ = "vendor_bank_account_history"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_vendor_bank_account_history_01"),
        UniqueConstraint(
            "dataset_id", "source_record_id", name="uq_vendor_bank_account_history_02"
        ),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_vendor_bank_account_history_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "vendor_id"],
            ["vendors.dataset_id", "vendors.id"],
            name="fk_vendor_bank_account_history_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "changed_by_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_vendor_bank_account_history_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "approved_by_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_vendor_bank_account_history_04",
            ondelete="RESTRICT",
        ),
        CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name="validity_window"),
        Index("ix_vendor_bank_account_history_01", "dataset_id"),
        Index("ix_vendor_bank_account_history_02", "dataset_id", "vendor_id"),
        Index("ix_vendor_bank_account_history_03", "dataset_id", "changed_by_id"),
        Index("ix_vendor_bank_account_history_04", "dataset_id", "approved_by_id"),
        Index("ix_vendor_bank_account_history_05", "dataset_id", "account_token"),
        Index("ix_vendor_bank_account_history_06", "dataset_id", "vendor_id", "valid_from"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    vendor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    account_token: Mapped[str] = mapped_column(String(160))
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    changed_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    approved_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun",
        viewonly=True,
        foreign_keys=lambda: [VendorBankAccountHistory.dataset_id],
    )
    vendor: Mapped[Vendor] = relationship(
        "Vendor",
        viewonly=True,
        foreign_keys=lambda: [
            VendorBankAccountHistory.dataset_id,
            VendorBankAccountHistory.vendor_id,
        ],
    )
    changed_by: Mapped[Employee | None] = relationship(
        "Employee",
        viewonly=True,
        foreign_keys=lambda: [
            VendorBankAccountHistory.dataset_id,
            VendorBankAccountHistory.changed_by_id,
        ],
    )
    approved_by: Mapped[Employee | None] = relationship(
        "Employee",
        viewonly=True,
        foreign_keys=lambda: [
            VendorBankAccountHistory.dataset_id,
            VendorBankAccountHistory.approved_by_id,
        ],
    )


class PurchaseOrder(Record, Base):
    """Recorded purchase-order headers; approval breaches remain representable."""

    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_purchase_orders_01"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_purchase_orders_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_purchase_orders_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "vendor_id"],
            ["vendors.dataset_id", "vendors.id"],
            name="fk_purchase_orders_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "requester_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_purchase_orders_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["department_id"], ["departments.id"], name="fk_purchase_orders_04", ondelete="RESTRICT"
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        CheckConstraint(
            "total_amount > '-Infinity'::numeric AND total_amount < 'Infinity'::numeric",
            name="finite_total_amount",
        ),
        Index("ix_purchase_orders_01", "dataset_id"),
        Index("ix_purchase_orders_02", "dataset_id", "vendor_id"),
        Index("ix_purchase_orders_03", "dataset_id", "requester_id"),
        Index("ix_purchase_orders_04", "department_id"),
        Index("ix_purchase_orders_05", "dataset_id", "ordered_at"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    order_number: Mapped[str] = mapped_column(String(100))
    vendor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    requester_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    department_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    ordered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    currency: Mapped[str] = mapped_column(String(3))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))
    status: Mapped[OrderStatus] = mapped_column(
        sql_enum(OrderStatus, "status"), server_default=text("'draft'"), default=OrderStatus.DRAFT
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [PurchaseOrder.dataset_id]
    )
    vendor: Mapped[Vendor] = relationship(
        "Vendor",
        viewonly=True,
        foreign_keys=lambda: [PurchaseOrder.dataset_id, PurchaseOrder.vendor_id],
    )
    requester: Mapped[Employee] = relationship(
        "Employee",
        viewonly=True,
        foreign_keys=lambda: [PurchaseOrder.dataset_id, PurchaseOrder.requester_id],
    )
    department: Mapped[Department] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [PurchaseOrder.department_id]
    )


class PurchaseOrderItem(Record, Base):
    """Normalized purchase-order lines."""

    __tablename__ = "purchase_order_items"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_purchase_order_items_01"),
        UniqueConstraint(
            "dataset_id", "purchase_order_id", "line_number", name="uq_purchase_order_items_02"
        ),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_purchase_order_items_03"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_purchase_order_items_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "purchase_order_id"],
            ["purchase_orders.dataset_id", "purchase_orders.id"],
            name="fk_purchase_order_items_02",
            ondelete="RESTRICT",
        ),
        CheckConstraint("line_number > 0", name="line_number"),
        CheckConstraint(
            "quantity > '-Infinity'::numeric AND quantity < 'Infinity'::numeric",
            name="finite_quantity",
        ),
        CheckConstraint(
            "unit_price > '-Infinity'::numeric AND unit_price < 'Infinity'::numeric",
            name="finite_unit_price",
        ),
        CheckConstraint(
            "line_amount > '-Infinity'::numeric AND line_amount < 'Infinity'::numeric",
            name="finite_line_amount",
        ),
        Index("ix_purchase_order_items_01", "dataset_id"),
        Index("ix_purchase_order_items_02", "dataset_id", "purchase_order_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    purchase_order_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    line_number: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6, asdecimal=True))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(20, 6, asdecimal=True))
    line_amount: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [PurchaseOrderItem.dataset_id]
    )
    purchase_order: Mapped[PurchaseOrder] = relationship(
        "PurchaseOrder",
        viewonly=True,
        foreign_keys=lambda: [PurchaseOrderItem.dataset_id, PurchaseOrderItem.purchase_order_id],
    )


class GoodsReceipt(Record, Base):
    """Goods receipt/return headers."""

    __tablename__ = "goods_receipts"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_goods_receipts_01"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_goods_receipts_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_goods_receipts_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "purchase_order_id"],
            ["purchase_orders.dataset_id", "purchase_orders.id"],
            name="fk_goods_receipts_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "received_by_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_goods_receipts_03",
            ondelete="RESTRICT",
        ),
        Index("ix_goods_receipts_01", "dataset_id"),
        Index("ix_goods_receipts_02", "dataset_id", "purchase_order_id"),
        Index("ix_goods_receipts_03", "dataset_id", "received_by_id"),
        Index("ix_goods_receipts_04", "dataset_id", "received_at"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    receipt_number: Mapped[str] = mapped_column(String(100))
    purchase_order_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    received_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[ReceiptKind] = mapped_column(
        sql_enum(ReceiptKind, "kind"), server_default=text("'receipt'"), default=ReceiptKind.RECEIPT
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [GoodsReceipt.dataset_id]
    )
    purchase_order: Mapped[PurchaseOrder] = relationship(
        "PurchaseOrder",
        viewonly=True,
        foreign_keys=lambda: [GoodsReceipt.dataset_id, GoodsReceipt.purchase_order_id],
    )
    received_by: Mapped[Employee | None] = relationship(
        "Employee",
        viewonly=True,
        foreign_keys=lambda: [GoodsReceipt.dataset_id, GoodsReceipt.received_by_id],
    )


class GoodsReceiptItem(Record, Base):
    """Receipt quantities per PO item; supports partial receipts and returns."""

    __tablename__ = "goods_receipt_items"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_goods_receipt_items_01"),
        UniqueConstraint(
            "dataset_id", "goods_receipt_id", "line_number", name="uq_goods_receipt_items_02"
        ),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_goods_receipt_items_03"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_goods_receipt_items_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "goods_receipt_id"],
            ["goods_receipts.dataset_id", "goods_receipts.id"],
            name="fk_goods_receipt_items_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "purchase_order_item_id"],
            ["purchase_order_items.dataset_id", "purchase_order_items.id"],
            name="fk_goods_receipt_items_03",
            ondelete="RESTRICT",
        ),
        CheckConstraint("line_number > 0", name="line_number"),
        CheckConstraint(
            "quantity > '-Infinity'::numeric AND quantity < 'Infinity'::numeric",
            name="finite_quantity",
        ),
        Index("ix_goods_receipt_items_01", "dataset_id"),
        Index("ix_goods_receipt_items_02", "dataset_id", "goods_receipt_id"),
        Index("ix_goods_receipt_items_03", "dataset_id", "purchase_order_item_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    goods_receipt_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    purchase_order_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    line_number: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6, asdecimal=True))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [GoodsReceiptItem.dataset_id]
    )
    goods_receipt: Mapped[GoodsReceipt] = relationship(
        "GoodsReceipt",
        viewonly=True,
        foreign_keys=lambda: [GoodsReceiptItem.dataset_id, GoodsReceiptItem.goods_receipt_id],
    )
    purchase_order_item: Mapped[PurchaseOrderItem] = relationship(
        "PurchaseOrderItem",
        viewonly=True,
        foreign_keys=lambda: [GoodsReceiptItem.dataset_id, GoodsReceiptItem.purchase_order_item_id],
    )


class Invoice(Record, Base):
    """Invoice headers; business invoice numbers deliberately are not unique."""

    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_invoices_01"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_invoices_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_invoices_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "vendor_id"],
            ["vendors.dataset_id", "vendors.id"],
            name="fk_invoices_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "purchase_order_id"],
            ["purchase_orders.dataset_id", "purchase_orders.id"],
            name="fk_invoices_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "submitted_by_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_invoices_04",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["department_id"], ["departments.id"], name="fk_invoices_05", ondelete="RESTRICT"
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        CheckConstraint(
            "net_amount > '-Infinity'::numeric AND net_amount < 'Infinity'::numeric",
            name="finite_net_amount",
        ),
        CheckConstraint(
            "tax_amount > '-Infinity'::numeric AND tax_amount < 'Infinity'::numeric",
            name="finite_tax_amount",
        ),
        CheckConstraint(
            "freight_amount > '-Infinity'::numeric AND freight_amount < 'Infinity'::numeric",
            name="finite_freight_amount",
        ),
        CheckConstraint(
            "gross_amount > '-Infinity'::numeric AND gross_amount < 'Infinity'::numeric",
            name="finite_gross_amount",
        ),
        Index("ix_invoices_dashboard_scope", "dataset_id", "department_id", "invoice_date"),
        Index("ix_invoices_01", "dataset_id"),
        Index("ix_invoices_02", "dataset_id", "vendor_id"),
        Index("ix_invoices_03", "dataset_id", "purchase_order_id"),
        Index("ix_invoices_04", "dataset_id", "submitted_by_id"),
        Index("ix_invoices_05", "department_id"),
        Index("ix_invoices_06", "dataset_id", "invoice_date"),
        Index("ix_invoices_07", "dataset_id", "vendor_id", "invoice_number"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    vendor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    purchase_order_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    submitted_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    department_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    invoice_number: Mapped[str] = mapped_column(String(120))
    invoice_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3))
    net_amount: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(20, 4, asdecimal=True), server_default=text("0"), default=0
    )
    freight_amount: Mapped[Decimal] = mapped_column(
        Numeric(20, 4, asdecimal=True), server_default=text("0"), default=0
    )
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))
    status: Mapped[InvoiceStatus] = mapped_column(
        sql_enum(InvoiceStatus, "status"),
        server_default=text("'posted'"),
        default=InvoiceStatus.POSTED,
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [Invoice.dataset_id]
    )
    vendor: Mapped[Vendor] = relationship(
        "Vendor", viewonly=True, foreign_keys=lambda: [Invoice.dataset_id, Invoice.vendor_id]
    )
    purchase_order: Mapped[PurchaseOrder | None] = relationship(
        "PurchaseOrder",
        viewonly=True,
        foreign_keys=lambda: [Invoice.dataset_id, Invoice.purchase_order_id],
    )
    submitted_by: Mapped[Employee | None] = relationship(
        "Employee",
        viewonly=True,
        foreign_keys=lambda: [Invoice.dataset_id, Invoice.submitted_by_id],
    )
    department: Mapped[Department] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [Invoice.department_id]
    )


class InvoiceItem(Record, Base):
    """Normalized invoice lines with optional PO-line matching."""

    __tablename__ = "invoice_items"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_invoice_items_01"),
        UniqueConstraint("dataset_id", "invoice_id", "line_number", name="uq_invoice_items_02"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_invoice_items_03"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_invoice_items_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "invoice_id"],
            ["invoices.dataset_id", "invoices.id"],
            name="fk_invoice_items_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "purchase_order_item_id"],
            ["purchase_order_items.dataset_id", "purchase_order_items.id"],
            name="fk_invoice_items_03",
            ondelete="RESTRICT",
        ),
        CheckConstraint("line_number > 0", name="line_number"),
        CheckConstraint(
            "quantity > '-Infinity'::numeric AND quantity < 'Infinity'::numeric",
            name="finite_quantity",
        ),
        CheckConstraint(
            "unit_price > '-Infinity'::numeric AND unit_price < 'Infinity'::numeric",
            name="finite_unit_price",
        ),
        CheckConstraint(
            "line_amount > '-Infinity'::numeric AND line_amount < 'Infinity'::numeric",
            name="finite_line_amount",
        ),
        Index("ix_invoice_items_01", "dataset_id"),
        Index("ix_invoice_items_02", "dataset_id", "invoice_id"),
        Index("ix_invoice_items_03", "dataset_id", "purchase_order_item_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    invoice_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    purchase_order_item_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    line_number: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6, asdecimal=True))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(20, 6, asdecimal=True))
    line_amount: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [InvoiceItem.dataset_id]
    )
    invoice: Mapped[Invoice] = relationship(
        "Invoice",
        viewonly=True,
        foreign_keys=lambda: [InvoiceItem.dataset_id, InvoiceItem.invoice_id],
    )
    purchase_order_item: Mapped[PurchaseOrderItem | None] = relationship(
        "PurchaseOrderItem",
        viewonly=True,
        foreign_keys=lambda: [InvoiceItem.dataset_id, InvoiceItem.purchase_order_item_id],
    )


class Payment(Record, Base):
    """Recorded payments only; no bank execution capability."""

    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_payments_01"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_payments_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_payments_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "vendor_id"],
            ["vendors.dataset_id", "vendors.id"],
            name="fk_payments_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "bank_account_history_id"],
            ["vendor_bank_account_history.dataset_id", "vendor_bank_account_history.id"],
            name="fk_payments_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "created_by_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_payments_04",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "amount > '-Infinity'::numeric AND amount < 'Infinity'::numeric", name="finite_amount"
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        Index("ix_payments_01", "dataset_id"),
        Index("ix_payments_02", "dataset_id", "vendor_id"),
        Index("ix_payments_03", "dataset_id", "bank_account_history_id"),
        Index("ix_payments_04", "dataset_id", "created_by_id"),
        Index("ix_payments_05", "dataset_id", "executed_at"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    payment_reference: Mapped[str] = mapped_column(String(120))
    vendor_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    bank_account_history_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    account_token: Mapped[str] = mapped_column(String(160))
    created_by_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))
    currency: Mapped[str] = mapped_column(String(3))
    status: Mapped[PaymentStatus] = mapped_column(
        sql_enum(PaymentStatus, "status"),
        server_default=text("'pending'"),
        default=PaymentStatus.PENDING,
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [Payment.dataset_id]
    )
    vendor: Mapped[Vendor] = relationship(
        "Vendor", viewonly=True, foreign_keys=lambda: [Payment.dataset_id, Payment.vendor_id]
    )
    bank_account_history: Mapped[VendorBankAccountHistory | None] = relationship(
        "VendorBankAccountHistory",
        viewonly=True,
        foreign_keys=lambda: [Payment.dataset_id, Payment.bank_account_history_id],
    )
    created_by: Mapped[Employee | None] = relationship(
        "Employee", viewonly=True, foreign_keys=lambda: [Payment.dataset_id, Payment.created_by_id]
    )


class PaymentAllocation(Record, Base):
    """Many-to-many settlement of invoices by payments."""

    __tablename__ = "payment_allocations"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_payment_allocations_01"),
        UniqueConstraint(
            "dataset_id", "payment_id", "invoice_id", name="uq_payment_allocations_02"
        ),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_payment_allocations_03"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_payment_allocations_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "payment_id"],
            ["payments.dataset_id", "payments.id"],
            name="fk_payment_allocations_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "invoice_id"],
            ["invoices.dataset_id", "invoices.id"],
            name="fk_payment_allocations_03",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "amount > '-Infinity'::numeric AND amount < 'Infinity'::numeric", name="finite_amount"
        ),
        Index("ix_payment_allocations_01", "dataset_id"),
        Index("ix_payment_allocations_02", "dataset_id", "payment_id"),
        Index("ix_payment_allocations_03", "dataset_id", "invoice_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    payment_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    invoice_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [PaymentAllocation.dataset_id]
    )
    payment: Mapped[Payment] = relationship(
        "Payment",
        viewonly=True,
        foreign_keys=lambda: [PaymentAllocation.dataset_id, PaymentAllocation.payment_id],
    )
    invoice: Mapped[Invoice] = relationship(
        "Invoice",
        viewonly=True,
        foreign_keys=lambda: [PaymentAllocation.dataset_id, PaymentAllocation.invoice_id],
    )


class ExpenseClaim(Record, Base):
    """Employee expense claims for approval/duplicate controls."""

    __tablename__ = "expense_claims"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_expense_claims_01"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_expense_claims_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_expense_claims_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "employee_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_expense_claims_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["department_id"], ["departments.id"], name="fk_expense_claims_03", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["dataset_id", "vendor_id"],
            ["vendors.dataset_id", "vendors.id"],
            name="fk_expense_claims_04",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "amount > '-Infinity'::numeric AND amount < 'Infinity'::numeric", name="finite_amount"
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        Index("ix_expense_claims_01", "dataset_id"),
        Index("ix_expense_claims_02", "dataset_id", "employee_id"),
        Index("ix_expense_claims_03", "department_id"),
        Index("ix_expense_claims_04", "dataset_id", "vendor_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    employee_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    department_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    vendor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    claim_number: Mapped[str] = mapped_column(String(100))
    expense_date: Mapped[date] = mapped_column(Date)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    description: Mapped[str] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 4, asdecimal=True))
    currency: Mapped[str] = mapped_column(String(3))
    status: Mapped[ClaimStatus] = mapped_column(
        sql_enum(ClaimStatus, "status"), server_default=text("'draft'"), default=ClaimStatus.DRAFT
    )

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [ExpenseClaim.dataset_id]
    )
    employee: Mapped[Employee] = relationship(
        "Employee",
        viewonly=True,
        foreign_keys=lambda: [ExpenseClaim.dataset_id, ExpenseClaim.employee_id],
    )
    department: Mapped[Department] = relationship(
        "Department", viewonly=True, foreign_keys=lambda: [ExpenseClaim.department_id]
    )
    vendor: Mapped[Vendor | None] = relationship(
        "Vendor",
        viewonly=True,
        foreign_keys=lambda: [ExpenseClaim.dataset_id, ExpenseClaim.vendor_id],
    )


class ApprovalRecord(Record, Base):
    """Typed approval events with exactly one source target."""

    __tablename__ = "approval_records"
    __table_args__ = (
        UniqueConstraint("dataset_id", "id", name="uq_approval_records_01"),
        UniqueConstraint("dataset_id", "source_record_id", name="uq_approval_records_02"),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_approval_records_01",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "vendor_id"],
            ["vendors.dataset_id", "vendors.id"],
            name="fk_approval_records_02",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "bank_account_history_id"],
            ["vendor_bank_account_history.dataset_id", "vendor_bank_account_history.id"],
            name="fk_approval_records_03",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "purchase_order_id"],
            ["purchase_orders.dataset_id", "purchase_orders.id"],
            name="fk_approval_records_04",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "invoice_id"],
            ["invoices.dataset_id", "invoices.id"],
            name="fk_approval_records_05",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "payment_id"],
            ["payments.dataset_id", "payments.id"],
            name="fk_approval_records_06",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "expense_claim_id"],
            ["expense_claims.dataset_id", "expense_claims.id"],
            name="fk_approval_records_07",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "actor_id"],
            ["employees.dataset_id", "employees.id"],
            name="fk_approval_records_08",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "num_nonnulls(vendor_id, bank_account_history_id, purchase_order_id, "
            "invoice_id, payment_id, expense_claim_id) = 1",
            name="one_target",
        ),
        CheckConstraint(
            "authority_amount > '-Infinity'::numeric AND authority_amount < 'Infinity'::numeric",
            name="finite_authority_amount",
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        Index("ix_approval_records_01", "dataset_id"),
        Index("ix_approval_records_02", "dataset_id", "vendor_id"),
        Index("ix_approval_records_03", "dataset_id", "bank_account_history_id"),
        Index("ix_approval_records_04", "dataset_id", "purchase_order_id"),
        Index("ix_approval_records_05", "dataset_id", "invoice_id"),
        Index("ix_approval_records_06", "dataset_id", "payment_id"),
        Index("ix_approval_records_07", "dataset_id", "expense_claim_id"),
        Index("ix_approval_records_08", "dataset_id", "actor_id"),
    )

    dataset_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True))
    source_record_id: Mapped[str] = mapped_column(String(160))
    vendor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    bank_account_history_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    purchase_order_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    invoice_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    payment_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    expense_claim_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    actor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    decision: Mapped[ApprovalDecision] = mapped_column(
        sql_enum(ApprovalDecision, "decision"),
        server_default=text("'pending'"),
        default=ApprovalDecision.PENDING,
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    authority_amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 4, asdecimal=True))
    currency: Mapped[str | None] = mapped_column(String(3))

    dataset: Mapped[DatasetGenerationRun] = relationship(
        "DatasetGenerationRun", viewonly=True, foreign_keys=lambda: [ApprovalRecord.dataset_id]
    )
    vendor: Mapped[Vendor | None] = relationship(
        "Vendor",
        viewonly=True,
        foreign_keys=lambda: [ApprovalRecord.dataset_id, ApprovalRecord.vendor_id],
    )
    bank_account_history: Mapped[VendorBankAccountHistory | None] = relationship(
        "VendorBankAccountHistory",
        viewonly=True,
        foreign_keys=lambda: [ApprovalRecord.dataset_id, ApprovalRecord.bank_account_history_id],
    )
    purchase_order: Mapped[PurchaseOrder | None] = relationship(
        "PurchaseOrder",
        viewonly=True,
        foreign_keys=lambda: [ApprovalRecord.dataset_id, ApprovalRecord.purchase_order_id],
    )
    invoice: Mapped[Invoice | None] = relationship(
        "Invoice",
        viewonly=True,
        foreign_keys=lambda: [ApprovalRecord.dataset_id, ApprovalRecord.invoice_id],
    )
    payment: Mapped[Payment | None] = relationship(
        "Payment",
        viewonly=True,
        foreign_keys=lambda: [ApprovalRecord.dataset_id, ApprovalRecord.payment_id],
    )
    expense_claim: Mapped[ExpenseClaim | None] = relationship(
        "ExpenseClaim",
        viewonly=True,
        foreign_keys=lambda: [ApprovalRecord.dataset_id, ApprovalRecord.expense_claim_id],
    )
    actor: Mapped[Employee | None] = relationship(
        "Employee",
        viewonly=True,
        foreign_keys=lambda: [ApprovalRecord.dataset_id, ApprovalRecord.actor_id],
    )
