"""Bounded authenticated report jobs, with database-backed artifacts."""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

DDL = (
    """CREATE TABLE report_snapshots (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        actor_id UUID NOT NULL,
        dataset_id UUID NOT NULL,
        request_id UUID NOT NULL,
        key_hash VARCHAR(64) NOT NULL,
        payload JSONB NOT NULL,
        status VARCHAR(12) NOT NULL,
        content BYTEA,
        checksum VARCHAR(64),
        CONSTRAINT uq_report_request UNIQUE (actor_id, key_hash),
        CONSTRAINT fk_report_actor FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE RESTRICT,
        CONSTRAINT fk_report_dataset FOREIGN KEY (dataset_id)
            REFERENCES dataset_generation_runs (id) ON DELETE RESTRICT,
        CONSTRAINT ck_report_snapshots_state CHECK (
          (status='ready' AND checksum IS NOT NULL AND content IS NOT NULL
           AND octet_length(content) BETWEEN 1 AND 8388608)
          OR (status IN ('queued','failed') AND content IS NULL AND checksum IS NULL))
    )""",
    "CREATE INDEX ix_report_owner ON report_snapshots (actor_id, created_at)",
    "CREATE INDEX ix_report_dataset ON report_snapshots (dataset_id)",
    "CREATE INDEX ix_report_queue ON report_snapshots (status, created_at)",
    "REVOKE DELETE ON report_snapshots FROM risklens_app",
)


def upgrade() -> None:
    for sql in DDL:
        op.execute(sql)


def downgrade() -> None:
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT FROM report_snapshots) THEN
            RAISE EXCEPTION 'Archive reports before downgrade';
        END IF;
    END $$""")
    op.execute("DROP TABLE report_snapshots")
