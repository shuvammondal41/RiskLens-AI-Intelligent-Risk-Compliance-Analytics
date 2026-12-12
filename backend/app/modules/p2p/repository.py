from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Invoice


class InvoiceRepository:
    """Dataset-scoped reads; the caller owns Session.begin()/commit/rollback."""

    def __init__(self, session: Session, dataset_id: UUID) -> None:
        self.session = session
        self.dataset_id = dataset_id

    def get(self, invoice_id: UUID) -> Invoice | None:
        return self.session.scalar(
            select(Invoice).where(
                Invoice.dataset_id == self.dataset_id,
                Invoice.id == invoice_id,
            )
        )

    def list(self, *, limit: int = 50, offset: int = 0) -> list[Invoice]:
        if not 1 <= limit <= 200 or offset < 0:
            raise ValueError("Limit must be 1..200 and offset must be nonnegative")
        return list(
            self.session.scalars(
                select(Invoice)
                .where(
                    Invoice.dataset_id == self.dataset_id,
                )
                .order_by(Invoice.invoice_date, Invoice.id)
                .limit(limit)
                .offset(offset)
            )
        )
