# ruff: noqa: E501
"""Stable analytical row-grain views. Access is controlled by export API or restricted BI role."""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

VIEWS = {
    "bi_transaction_analysis": """
        SELECT i.dataset_id, i.id AS invoice_id, i.department_id, i.vendor_id,
               i.invoice_date, i.status, i.currency, i.gross_amount,
               EXISTS (SELECT 1 FROM control_violations v WHERE v.dataset_id = i.dataset_id AND v.invoice_id = i.id) AS has_control_exception
        FROM invoices i
    """,
    "bi_control_effectiveness": """
        SELECT r.dataset_id, r.id AS run_id, r.control_definition_id, d.code AS control_code,
               d.version AS control_version, r.as_of, r.status,
               r.parameters #>> '{scope,department_id}' AS department_id,
               NULLIF(r.summary ->> 'records_processed', '')::integer AS records_processed,
               NULLIF(r.summary ->> 'exception_count', '')::integer AS exception_count
        FROM control_execution_runs r JOIN control_definitions d ON d.id = r.control_definition_id
    """,
    "bi_risk_assessment": """
        SELECT r.dataset_id, r.id AS risk_id, r.department_id, r.category, r.status,
               r.assessment_stale, a.id AS assessment_id, a.assessed_at,
               a.likelihood, a.impact, a.inherent_score, a.residual_score,
               a.exposure_amount, a.currency AS exposure_currency
        FROM risk_register r LEFT JOIN LATERAL (
            SELECT x.* FROM risk_assessments x
            WHERE x.dataset_id = r.dataset_id AND x.risk_id = r.id
            ORDER BY x.assessed_at DESC, x.id DESC LIMIT 1
        ) a ON true
    """,
    "bi_audit_findings": """
        SELECT f.dataset_id, f.id AS finding_id, f.engagement_id, e.department_id,
               f.severity, f.status, f.due_date, f.financial_exposure,
               f.exposure_currency, f.created_at
        FROM audit_findings f JOIN audit_engagements e
          ON e.dataset_id = f.dataset_id AND e.id = f.engagement_id
    """,
    "bi_remediation_tracking": """
        SELECT a.dataset_id, a.id AS action_id, a.finding_id, e.department_id,
               a.assigned_to_id, a.due_date, a.status, a.completed_at, a.verified_at,
               (a.status <> 'completed' AND a.due_date < (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date) AS is_overdue
        FROM remediation_actions a JOIN audit_findings f
          ON f.dataset_id = a.dataset_id AND f.id = a.finding_id
        JOIN audit_engagements e ON e.dataset_id = f.dataset_id AND e.id = f.engagement_id
    """,
}


def upgrade() -> None:
    for name, sql in VIEWS.items():
        op.execute(f"CREATE VIEW {name} AS {sql}")


def downgrade() -> None:
    for name in reversed(VIEWS):
        op.execute(f"DROP VIEW {name}")
