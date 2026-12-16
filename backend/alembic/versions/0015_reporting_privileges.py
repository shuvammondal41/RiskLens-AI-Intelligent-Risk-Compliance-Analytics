"""Restrict the reporting role to analytical views and keep them read only."""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

VIEWS = (
    "bi_transaction_analysis, bi_control_effectiveness, bi_risk_assessment, "
    "bi_audit_findings, bi_remediation_tracking"
)


def upgrade() -> None:
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT ON TABLES FROM risklens_reader"
    )
    op.execute("""
        DO $$ DECLARE item record;
        BEGIN
            FOR item IN SELECT tablename FROM pg_tables
                WHERE schemaname = 'public' AND tableowner = current_user
            LOOP
                EXECUTE format('REVOKE SELECT ON public.%I FROM risklens_reader', item.tablename);
            END LOOP;
        END $$""")
    op.execute(f"GRANT SELECT ON {VIEWS} TO risklens_reader")
    op.execute(f"REVOKE INSERT, UPDATE, DELETE ON {VIEWS} FROM risklens_app")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM risklens_app")


def downgrade() -> None:
    # A downgrade must never silently restore access to secrets or DML on views.
    op.execute(f"REVOKE SELECT ON {VIEWS} FROM risklens_reader")
