from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.model import Record
from app.modules.identity.models import User
from app.modules.system.models import DatasetGenerationRun


class ReportSnapshot(Record, Base):
    __tablename__ = "report_snapshots"
    __table_args__ = (
        ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_report_actor", ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_generation_runs.id"],
            name="fk_report_dataset",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("actor_id", "key_hash", name="uq_report_request"),
        Index("ix_report_owner", "actor_id", "created_at"),
        Index("ix_report_dataset", "dataset_id"),
        Index("ix_report_queue", "status", "created_at"),
        CheckConstraint(
            """(status='ready' AND checksum IS NOT NULL AND content IS NOT NULL
           AND octet_length(content) BETWEEN 1 AND 8388608)
          OR (status IN ('queued','failed') AND content IS NULL AND checksum IS NULL)""",
            name="state",
        ),
    )
    actor_id: Mapped[UUID]
    dataset_id: Mapped[UUID]
    request_id: Mapped[UUID]
    key_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(12))
    content: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    checksum: Mapped[str | None] = mapped_column(String(64))
    actor: Mapped[User] = relationship()
    dataset: Mapped[DatasetGenerationRun] = relationship()
