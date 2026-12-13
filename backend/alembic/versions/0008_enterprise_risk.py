# ruff: noqa: E501
"""Illustrative ERM; preserve legacy registers/assessments without inventing scores."""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

DDL = (
    "CREATE TABLE risk_policies (\n    id UUID NOT NULL DEFAULT gen_random_uuid(),\n    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    version INTEGER NOT NULL,\n    created_by_id UUID NOT NULL,\n    configuration JSONB NOT NULL,\n    CONSTRAINT pk_risk_policies PRIMARY KEY (id),\n    CONSTRAINT uq_risk_policies_version UNIQUE (version),\n    CONSTRAINT fk_risk_policies_01 FOREIGN KEY (created_by_id) REFERENCES users (id) ON DELETE RESTRICT,\n    CONSTRAINT ck_risk_policies_version CHECK (version > 0),\n    CONSTRAINT ck_risk_policies_configuration CHECK (jsonb_typeof(configuration) = 'object')\n)",
    "CREATE INDEX ix_risk_policies_01 ON risk_policies (created_by_id)",
    "ALTER TABLE risk_register ADD COLUMN policy_id UUID",
    "ALTER TABLE risk_register ADD COLUMN created_by_id UUID",
    "ALTER TABLE risk_register ADD COLUMN category VARCHAR(40)",
    "ALTER TABLE risk_register ADD COLUMN business_process VARCHAR(160)",
    "ALTER TABLE risk_register ADD COLUMN root_cause TEXT",
    "ALTER TABLE risk_register ADD COLUMN mitigation_strategy TEXT",
    "ALTER TABLE risk_register ADD COLUMN review_date DATE",
    "ALTER TABLE risk_register ADD COLUMN appetite_limit NUMERIC(8,4)",
    "ALTER TABLE risk_register ADD COLUMN lock_version INTEGER DEFAULT 1 NOT NULL",
    "ALTER TABLE risk_register ADD COLUMN assessment_stale BOOLEAN DEFAULT true NOT NULL",
    "ALTER TABLE risk_register ADD COLUMN escalated BOOLEAN DEFAULT false NOT NULL",
    "ALTER TABLE risk_register ADD CONSTRAINT fk_risk_register_04 FOREIGN KEY (policy_id) REFERENCES risk_policies (id) ON DELETE RESTRICT",
    "ALTER TABLE risk_register ADD CONSTRAINT fk_risk_register_05 FOREIGN KEY (created_by_id) REFERENCES users (id) ON DELETE RESTRICT",
    "ALTER TABLE risk_register ADD CONSTRAINT ck_risk_register_lock_version CHECK (lock_version > 0)",
    "ALTER TABLE risk_register ADD CONSTRAINT ck_risk_register_appetite_limit CHECK (appetite_limit IS NULL OR appetite_limit BETWEEN 0 AND 25)",
    "CREATE INDEX ix_risk_register_04 ON risk_register (policy_id)",
    "CREATE INDEX ix_risk_register_05 ON risk_register (created_by_id)",
    "CREATE INDEX ix_risk_register_06 ON risk_register (department_id, review_date)",
    "ALTER TABLE risk_assessments ADD COLUMN policy_id UUID",
    "ALTER TABLE risk_assessments ADD COLUMN register_version INTEGER",
    "ALTER TABLE risk_assessments ADD COLUMN financial_impact SMALLINT",
    "ALTER TABLE risk_assessments ADD COLUMN operational_impact SMALLINT",
    "ALTER TABLE risk_assessments ADD COLUMN effectiveness NUMERIC(5,4)",
    "ALTER TABLE risk_assessments ADD COLUMN inherent_score SMALLINT",
    "ALTER TABLE risk_assessments ADD COLUMN residual_score NUMERIC(8,4)",
    "ALTER TABLE risk_assessments ADD COLUMN details JSONB",
    "ALTER TABLE risk_assessments ADD CONSTRAINT fk_risk_assessments_04 FOREIGN KEY (policy_id) REFERENCES risk_policies (id) ON DELETE RESTRICT",
    "ALTER TABLE risk_assessments ADD CONSTRAINT uq_risk_assessments_02 UNIQUE (dataset_id, risk_id, id)",
    "ALTER TABLE risk_assessments ADD CONSTRAINT uq_risk_assessments_03 UNIQUE (dataset_id, risk_id, register_version)",
    "ALTER TABLE risk_assessments ADD CONSTRAINT ck_risk_assessments_register_version CHECK (register_version IS NULL OR register_version > 0)",
    "ALTER TABLE risk_assessments ADD CONSTRAINT ck_risk_assessments_scoring_bundle CHECK ((details IS NULL AND policy_id IS NULL AND register_version IS NULL AND financial_impact IS NULL AND operational_impact IS NULL AND effectiveness IS NULL AND inherent_score IS NULL AND residual_score IS NULL) OR (jsonb_typeof(details) = 'object' AND policy_id IS NOT NULL AND register_version IS NOT NULL AND financial_impact IS NOT NULL AND operational_impact IS NOT NULL AND effectiveness IS NOT NULL AND inherent_score IS NOT NULL AND residual_score IS NOT NULL))",
    "ALTER TABLE risk_assessments ADD CONSTRAINT ck_risk_assessments_illustrative_score CHECK (details IS NULL OR (financial_impact BETWEEN 1 AND 5 AND operational_impact BETWEEN 1 AND 5 AND impact = greatest(financial_impact, operational_impact) AND effectiveness BETWEEN 0 AND 1 AND inherent_score = likelihood * impact AND residual_score = inherent_score * (1 - effectiveness) AND residual_score BETWEEN 0 AND 25 AND (exposure_amount IS NULL OR exposure_amount >= 0)))",
    "CREATE INDEX ix_risk_assessments_05 ON risk_assessments (policy_id)",
    "ALTER TABLE anomaly_scoring_runs ADD CONSTRAINT uq_anomaly_scoring_runs_dataset_id UNIQUE (dataset_id, id)",
    "CREATE TABLE risk_change_events (\n    id UUID NOT NULL DEFAULT gen_random_uuid(),\n    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    dataset_id UUID NOT NULL,\n    risk_id UUID NOT NULL,\n    actor_id UUID NOT NULL,\n    assessment_id UUID,\n    version INTEGER NOT NULL,\n    action VARCHAR(30) NOT NULL,\n    rationale TEXT NOT NULL,\n    before_state JSONB NOT NULL,\n    after_state JSONB NOT NULL,\n    CONSTRAINT pk_risk_change_events PRIMARY KEY (id),\n    CONSTRAINT uq_risk_change_events_version UNIQUE (dataset_id, risk_id, version),\n    CONSTRAINT fk_risk_change_events_01 FOREIGN KEY (dataset_id, risk_id) REFERENCES risk_register (dataset_id, id) ON DELETE RESTRICT,\n    CONSTRAINT fk_risk_change_events_02 FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_risk_change_events_03 FOREIGN KEY (dataset_id, risk_id, assessment_id) REFERENCES risk_assessments (dataset_id, risk_id, id) ON DELETE RESTRICT,\n    CONSTRAINT ck_risk_change_events_version CHECK (version > 0),\n    CONSTRAINT ck_risk_change_events_action CHECK (action IN ('create','edit','assess','review','accept','escalate','mitigate','close','reopen','link_control','link_evidence')),\n    CONSTRAINT ck_risk_change_events_rationale CHECK (length(trim(rationale)) BETWEEN 1 AND 4000),\n    CONSTRAINT ck_risk_change_events_states CHECK (jsonb_typeof(before_state) = 'object' AND jsonb_typeof(after_state) = 'object')\n)",
    "CREATE INDEX ix_risk_change_events_01 ON risk_change_events (dataset_id, risk_id, version)",
    "CREATE INDEX ix_risk_change_events_02 ON risk_change_events (actor_id)",
    "CREATE INDEX ix_risk_change_events_03 ON risk_change_events (dataset_id, risk_id, assessment_id)",
    "CREATE TABLE risk_evidence_links (\n    id UUID NOT NULL DEFAULT gen_random_uuid(),\n    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),\n    dataset_id UUID NOT NULL,\n    risk_id UUID NOT NULL,\n    linked_by_id UUID NOT NULL,\n    violation_id UUID,\n    evidence_id UUID,\n    anomaly_run_id UUID,\n    invoice_id UUID,\n    kind VARCHAR(16) NOT NULL,\n    description TEXT NOT NULL,\n    checksum VARCHAR(64) NOT NULL,\n    snapshot JSONB NOT NULL,\n    CONSTRAINT pk_risk_evidence_links PRIMARY KEY (id),\n    CONSTRAINT fk_risk_evidence_links_01 FOREIGN KEY (dataset_id, risk_id) REFERENCES risk_register (dataset_id, id) ON DELETE RESTRICT,\n    CONSTRAINT fk_risk_evidence_links_02 FOREIGN KEY (linked_by_id) REFERENCES users (id) ON DELETE RESTRICT,\n    CONSTRAINT fk_risk_evidence_links_03 FOREIGN KEY (dataset_id, violation_id) REFERENCES control_violations (dataset_id, id) ON DELETE RESTRICT,\n    CONSTRAINT fk_risk_evidence_links_04 FOREIGN KEY (dataset_id, evidence_id) REFERENCES evidence_records (dataset_id, id) ON DELETE RESTRICT,\n    CONSTRAINT fk_risk_evidence_links_05 FOREIGN KEY (dataset_id, anomaly_run_id) REFERENCES anomaly_scoring_runs (dataset_id, id) ON DELETE RESTRICT,\n    CONSTRAINT fk_risk_evidence_links_06 FOREIGN KEY (dataset_id, invoice_id) REFERENCES invoices (dataset_id, id) ON DELETE RESTRICT,\n    CONSTRAINT ck_risk_evidence_links_target CHECK ((kind = 'note' AND violation_id IS NULL AND evidence_id IS NULL AND anomaly_run_id IS NULL AND invoice_id IS NULL) OR (kind = 'control' AND violation_id IS NOT NULL AND evidence_id IS NULL AND anomaly_run_id IS NULL AND invoice_id IS NULL) OR (kind = 'audit' AND evidence_id IS NOT NULL AND violation_id IS NULL AND anomaly_run_id IS NULL AND invoice_id IS NULL) OR (kind = 'anomaly' AND anomaly_run_id IS NOT NULL AND invoice_id IS NOT NULL AND violation_id IS NULL AND evidence_id IS NULL)),\n    CONSTRAINT ck_risk_evidence_links_checksum CHECK (checksum ~ '^[0-9a-f]{64}$'),\n    CONSTRAINT ck_risk_evidence_links_snapshot CHECK (jsonb_typeof(snapshot) = 'object'),\n    CONSTRAINT ck_risk_evidence_links_description CHECK (length(trim(description)) BETWEEN 1 AND 4000)\n)",
    "CREATE INDEX ix_risk_evidence_links_01 ON risk_evidence_links (dataset_id, risk_id)",
    "CREATE INDEX ix_risk_evidence_links_02 ON risk_evidence_links (linked_by_id)",
    "CREATE INDEX ix_risk_evidence_links_03 ON risk_evidence_links (dataset_id, violation_id)",
    "CREATE INDEX ix_risk_evidence_links_04 ON risk_evidence_links (dataset_id, evidence_id)",
    "CREATE INDEX ix_risk_evidence_links_05 ON risk_evidence_links (dataset_id, anomaly_run_id)",
    "CREATE INDEX ix_risk_evidence_links_06 ON risk_evidence_links (dataset_id, invoice_id)",
    "REVOKE UPDATE, DELETE ON risk_policies FROM risklens_app",
    "REVOKE UPDATE, DELETE ON risk_change_events FROM risklens_app",
    "REVOKE UPDATE, DELETE ON risk_evidence_links FROM risklens_app",
    "REVOKE UPDATE, DELETE ON risk_assessments FROM risklens_app",
    "REVOKE UPDATE, DELETE ON risk_control_mappings FROM risklens_app",
)

ROLLBACK = (
    "DROP TABLE risk_evidence_links",
    "DROP TABLE risk_change_events",
    "ALTER TABLE anomaly_scoring_runs DROP CONSTRAINT uq_anomaly_scoring_runs_dataset_id",
    "DROP INDEX ix_risk_assessments_05",
    "ALTER TABLE risk_assessments DROP CONSTRAINT ck_risk_assessments_illustrative_score",
    "ALTER TABLE risk_assessments DROP CONSTRAINT ck_risk_assessments_scoring_bundle",
    "ALTER TABLE risk_assessments DROP CONSTRAINT ck_risk_assessments_register_version",
    "ALTER TABLE risk_assessments DROP CONSTRAINT uq_risk_assessments_03",
    "ALTER TABLE risk_assessments DROP CONSTRAINT uq_risk_assessments_02",
    "ALTER TABLE risk_assessments DROP CONSTRAINT fk_risk_assessments_04",
    "ALTER TABLE risk_assessments DROP COLUMN details",
    "ALTER TABLE risk_assessments DROP COLUMN residual_score",
    "ALTER TABLE risk_assessments DROP COLUMN inherent_score",
    "ALTER TABLE risk_assessments DROP COLUMN effectiveness",
    "ALTER TABLE risk_assessments DROP COLUMN operational_impact",
    "ALTER TABLE risk_assessments DROP COLUMN financial_impact",
    "ALTER TABLE risk_assessments DROP COLUMN register_version",
    "ALTER TABLE risk_assessments DROP COLUMN policy_id",
    "DROP INDEX ix_risk_register_06",
    "DROP INDEX ix_risk_register_05",
    "DROP INDEX ix_risk_register_04",
    "ALTER TABLE risk_register DROP CONSTRAINT ck_risk_register_appetite_limit",
    "ALTER TABLE risk_register DROP CONSTRAINT ck_risk_register_lock_version",
    "ALTER TABLE risk_register DROP CONSTRAINT fk_risk_register_05",
    "ALTER TABLE risk_register DROP CONSTRAINT fk_risk_register_04",
    "ALTER TABLE risk_register DROP COLUMN escalated",
    "ALTER TABLE risk_register DROP COLUMN assessment_stale",
    "ALTER TABLE risk_register DROP COLUMN lock_version",
    "ALTER TABLE risk_register DROP COLUMN appetite_limit",
    "ALTER TABLE risk_register DROP COLUMN review_date",
    "ALTER TABLE risk_register DROP COLUMN mitigation_strategy",
    "ALTER TABLE risk_register DROP COLUMN root_cause",
    "ALTER TABLE risk_register DROP COLUMN business_process",
    "ALTER TABLE risk_register DROP COLUMN category",
    "ALTER TABLE risk_register DROP COLUMN created_by_id",
    "ALTER TABLE risk_register DROP COLUMN policy_id",
    "DROP TABLE risk_policies",
    "GRANT UPDATE, DELETE ON risk_assessments, risk_control_mappings TO risklens_app",
)


def upgrade():
    for sql in DDL:
        op.execute(sql)


def downgrade():
    # Destructive derived-history rollback; disposable databases only.
    for sql in ROLLBACK:
        op.execute(sql)
