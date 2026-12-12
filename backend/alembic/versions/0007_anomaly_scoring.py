# ruff: noqa: E501
"""Durable anomaly recommendations and independent append-only reviews."""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

DDL = (
    "CREATE TABLE anomaly_scoring_runs (\n    id UUID NOT NULL DEFAULT gen_random_uuid(),\n    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    dataset_id UUID NOT NULL,\n    model_version_id UUID NOT NULL,\n    requested_by_id UUID NOT NULL,\n    department_id UUID,\n    fingerprint VARCHAR(64) NOT NULL,\n    status VARCHAR(16) NOT NULL,\n    parameters JSONB NOT NULL,\n    result JSONB NOT NULL,\n    CONSTRAINT pk_anomaly_scoring_runs PRIMARY KEY (id),\n    CONSTRAINT fk_anomaly_scoring_runs_01 FOREIGN KEY (dataset_id) REFERENCES dataset_generation_runs (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_anomaly_scoring_runs_02 FOREIGN KEY (model_version_id) REFERENCES model_versions (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_anomaly_scoring_runs_03 FOREIGN KEY (requested_by_id) REFERENCES users (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_anomaly_scoring_runs_04 FOREIGN KEY (department_id) REFERENCES departments (id) ON DELETE RESTRICT,\n    CONSTRAINT uq_anomaly_scoring_fingerprint UNIQUE (fingerprint),\n    CONSTRAINT ck_anomaly_scoring_runs_fingerprint CHECK (fingerprint ~ '^[0-9a-f]{64}$'),\n    CONSTRAINT ck_anomaly_scoring_runs_status CHECK (status IN ('queued', 'succeeded', 'failed')),\n    CONSTRAINT ck_anomaly_scoring_runs_parameters CHECK (jsonb_typeof(parameters) = 'object'),\n    CONSTRAINT ck_anomaly_scoring_runs_result CHECK (jsonb_typeof(result) = 'object')\n)",
    "CREATE INDEX ix_anomaly_scoring_runs_01 ON anomaly_scoring_runs (dataset_id)",
    "CREATE INDEX ix_anomaly_scoring_runs_02 ON anomaly_scoring_runs (model_version_id)",
    "CREATE INDEX ix_anomaly_scoring_runs_03 ON anomaly_scoring_runs (requested_by_id)",
    "CREATE INDEX ix_anomaly_scoring_runs_04 ON anomaly_scoring_runs (department_id)",
    "CREATE TABLE anomaly_reviews (\n    id UUID NOT NULL DEFAULT gen_random_uuid(),\n    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    run_id UUID NOT NULL,\n    reviewer_id UUID NOT NULL,\n    invoice_id UUID NOT NULL,\n    decision VARCHAR(40) NOT NULL,\n    rationale TEXT NOT NULL,\n    CONSTRAINT pk_anomaly_reviews PRIMARY KEY (id),\n    CONSTRAINT fk_anomaly_reviews_01 FOREIGN KEY (run_id) REFERENCES anomaly_scoring_runs (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_anomaly_reviews_02 FOREIGN KEY (reviewer_id) REFERENCES users (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_anomaly_reviews_03 FOREIGN KEY (invoice_id) REFERENCES invoices (id) ON DELETE RESTRICT,\n    CONSTRAINT ck_anomaly_reviews_decision CHECK (decision IN ('dismissed', 'needs_information', 'escalated_for_investigation')),\n    CONSTRAINT ck_anomaly_reviews_rationale CHECK (length(trim(rationale)) BETWEEN 1 AND 2000)\n)",
    "CREATE INDEX ix_anomaly_reviews_01 ON anomaly_reviews (run_id)",
    "CREATE INDEX ix_anomaly_reviews_02 ON anomaly_reviews (reviewer_id)",
    "CREATE INDEX ix_anomaly_reviews_03 ON anomaly_reviews (invoice_id)",
    "REVOKE UPDATE, DELETE ON anomaly_reviews FROM risklens_app",
)


def upgrade():
    for sql in DDL:
        op.execute(sql)


def downgrade():
    op.execute("DROP TABLE anomaly_reviews")
    op.execute("DROP TABLE anomaly_scoring_runs")
