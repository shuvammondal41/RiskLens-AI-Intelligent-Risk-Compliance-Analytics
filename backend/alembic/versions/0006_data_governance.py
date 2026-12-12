# ruff: noqa: E501
"""Preserved invoice uploads, validation evidence and append-only reviews."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

DDL = (
    "CREATE TABLE ingestion_uploads (\n    id UUID NOT NULL DEFAULT gen_random_uuid(),\n    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    dataset_id UUID NOT NULL,\n    uploaded_by_id UUID NOT NULL,\n    department_id UUID,\n    filename VARCHAR(160) NOT NULL,\n    format VARCHAR(8) NOT NULL,\n    file_hash VARCHAR(64) NOT NULL,\n    content BYTEA NOT NULL,\n    manifest JSONB NOT NULL,\n    rows JSONB NOT NULL,\n    CONSTRAINT pk_ingestion_uploads PRIMARY KEY (id),\n    CONSTRAINT fk_ingestion_uploads_01 FOREIGN KEY (dataset_id) REFERENCES dataset_generation_runs (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_ingestion_uploads_02 FOREIGN KEY (uploaded_by_id) REFERENCES users (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_ingestion_uploads_03 FOREIGN KEY (department_id) REFERENCES departments (id) ON DELETE RESTRICT,\n    CONSTRAINT ck_ingestion_uploads_file_hash CHECK (file_hash ~ '^[0-9a-f]{64}$'),\n    CONSTRAINT ck_ingestion_uploads_size CHECK (octet_length(content) BETWEEN 1 AND 5242880),\n    CONSTRAINT ck_ingestion_uploads_format CHECK (format IN ('csv', 'xlsx')),\n    CONSTRAINT ck_ingestion_uploads_manifest CHECK (jsonb_typeof(manifest) = 'object'),\n    CONSTRAINT ck_ingestion_uploads_rows CHECK (jsonb_typeof(rows) = 'array' AND jsonb_array_length(rows) BETWEEN 1 AND 10000)\n)",
    "CREATE INDEX ix_ingestion_uploads_01 ON ingestion_uploads (dataset_id)",
    "CREATE INDEX ix_ingestion_uploads_02 ON ingestion_uploads (uploaded_by_id)",
    "CREATE INDEX ix_ingestion_uploads_03 ON ingestion_uploads (department_id)",
    "REVOKE UPDATE, DELETE ON ingestion_uploads FROM risklens_app",
    "CREATE TABLE quality_validation_runs (\n    id UUID NOT NULL DEFAULT gen_random_uuid(),\n    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    upload_id UUID NOT NULL,\n    requested_by_id UUID NOT NULL,\n    fingerprint VARCHAR(64) NOT NULL,\n    report JSONB NOT NULL,\n    CONSTRAINT pk_quality_validation_runs PRIMARY KEY (id),\n    CONSTRAINT fk_quality_validation_runs_01 FOREIGN KEY (upload_id) REFERENCES ingestion_uploads (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_quality_validation_runs_02 FOREIGN KEY (requested_by_id) REFERENCES users (id) ON DELETE RESTRICT,\n    CONSTRAINT ck_quality_validation_runs_fingerprint CHECK (fingerprint ~ '^[0-9a-f]{64}$'),\n    CONSTRAINT ck_quality_validation_runs_report CHECK (jsonb_typeof(report) = 'object'),\n    CONSTRAINT uq_quality_validation_fingerprint UNIQUE (fingerprint)\n)",
    "CREATE INDEX ix_quality_validation_runs_01 ON quality_validation_runs (upload_id)",
    "CREATE INDEX ix_quality_validation_runs_02 ON quality_validation_runs (requested_by_id)",
    "REVOKE UPDATE, DELETE ON quality_validation_runs FROM risklens_app",
    "CREATE TABLE quality_exception_reviews (\n    id UUID NOT NULL DEFAULT gen_random_uuid(),\n    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    run_id UUID NOT NULL,\n    reviewer_id UUID NOT NULL,\n    row_number INTEGER NOT NULL,\n    decision VARCHAR(40) NOT NULL,\n    rationale TEXT NOT NULL,\n    CONSTRAINT pk_quality_exception_reviews PRIMARY KEY (id),\n    CONSTRAINT fk_quality_exception_reviews_01 FOREIGN KEY (run_id) REFERENCES quality_validation_runs (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_quality_exception_reviews_02 FOREIGN KEY (reviewer_id) REFERENCES users (id) ON DELETE RESTRICT,\n    CONSTRAINT ck_quality_exception_reviews_row_number CHECK (row_number BETWEEN 2 AND 10001),\n    CONSTRAINT ck_quality_exception_reviews_decision CHECK (decision IN ('confirmed_invalid', 'accepted_for_investigation', 'needs_information')),\n    CONSTRAINT ck_quality_exception_reviews_rationale CHECK (length(trim(rationale)) BETWEEN 1 AND 2000)\n)",
    "CREATE INDEX ix_quality_exception_reviews_01 ON quality_exception_reviews (run_id)",
    "CREATE INDEX ix_quality_exception_reviews_02 ON quality_exception_reviews (reviewer_id)",
    "REVOKE UPDATE, DELETE ON quality_exception_reviews FROM risklens_app",
)


def upgrade():
    for sql in DDL:
        op.execute(sql)


def downgrade():
    op.execute("DROP TABLE quality_exception_reviews")
    op.execute("DROP TABLE quality_validation_runs")
    op.execute("DROP TABLE ingestion_uploads")
