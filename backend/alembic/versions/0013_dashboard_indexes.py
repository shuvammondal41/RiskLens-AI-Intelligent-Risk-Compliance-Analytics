"""Indexes for bounded dashboard dataset, date, department and completion filters.

CREATE INDEX CONCURRENTLY requires a migration transaction exception on populated
deployments. This migration uses ordinary creation and should be scheduled with a
reviewed maintenance window and lock timeout.
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_invoices_dashboard_scope", "invoices", "dataset_id, department_id, invoice_date"),
    ("ix_control_runs_dashboard", "control_execution_runs", "dataset_id, completed_at"),
    ("ix_audit_findings_dashboard", "audit_findings", "dataset_id, created_at"),
    ("ix_remediation_dashboard_due", "remediation_actions", "dataset_id, due_date"),
    ("ix_model_evaluations_dashboard", "model_evaluations", "dataset_id, evaluated_at"),
)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    for name, table, columns in INDEXES:
        op.execute(f"CREATE INDEX {name} ON {table} ({columns})")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '5s'")
    for name, _, _ in reversed(INDEXES):
        op.execute(f"DROP INDEX {name}")
