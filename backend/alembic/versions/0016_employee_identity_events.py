"""Dataset-scoped source system account changes, independent of login accounts."""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

DDL = (
    """CREATE TABLE employee_identity_events (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        dataset_id UUID NOT NULL,
        employee_id UUID NOT NULL,
        source_record_id VARCHAR(160) NOT NULL,
        identity_ref VARCHAR(160) NOT NULL,
        effective_at TIMESTAMPTZ NOT NULL,
        is_active BOOLEAN NOT NULL,
        CONSTRAINT uq_identity_source UNIQUE (dataset_id, source_record_id),
        CONSTRAINT uq_identity_event UNIQUE (dataset_id, employee_id, effective_at),
        CONSTRAINT fk_identity_employee FOREIGN KEY (dataset_id, employee_id)
            REFERENCES employees (dataset_id, id) ON DELETE RESTRICT,
        CONSTRAINT ck_employee_identity_events_identity_reference CHECK (btrim(identity_ref) <> '')
    )""",
    """CREATE INDEX ix_identity_asof ON employee_identity_events
       (dataset_id, employee_id, effective_at DESC) INCLUDE (is_active)""",
    """CREATE TRIGGER guard_source_snapshot BEFORE INSERT OR UPDATE OR DELETE
       ON employee_identity_events FOR EACH ROW
       EXECUTE FUNCTION risklens_guard_source_snapshot()""",
    """CREATE TRIGGER touch_updated_at BEFORE UPDATE ON employee_identity_events
       FOR EACH ROW EXECUTE FUNCTION risklens_touch_updated_at()""",
    "REVOKE UPDATE, DELETE ON employee_identity_events FROM risklens_app",
)


def upgrade() -> None:
    for sql in DDL:
        op.execute(sql)


def downgrade() -> None:
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT FROM employee_identity_events) THEN
            RAISE EXCEPTION 'Refusing to discard source identity evidence';
        END IF;
    END $$""")
    op.execute("DROP TABLE employee_identity_events")
