# ruff: noqa: E501
"""Additive governance enrollment, immutable review history and AI risks/incidents.

No legacy status backfill or approval is performed. New-table indexes are built
transactionally on empty tables; no existing populated table receives an index.
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

DDL = (
    "CREATE TABLE model_governance (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), model_version_id UUID NOT NULL, owner_id UUID NOT NULL, department_id UUID NOT NULL, state VARCHAR(24) NOT NULL, revision INTEGER NOT NULL, card JSONB NOT NULL, policy JSONB NOT NULL, next_review DATE, approved_digest VARCHAR(64), CONSTRAINT pk_model_governance PRIMARY KEY (id), CONSTRAINT uq_model_governance_01 UNIQUE (model_version_id), CONSTRAINT fk_model_governance_01 FOREIGN KEY (model_version_id) REFERENCES model_versions (id) ON DELETE RESTRICT, CONSTRAINT fk_model_governance_02 FOREIGN KEY (owner_id) REFERENCES users (id) ON DELETE RESTRICT, CONSTRAINT fk_model_governance_03 FOREIGN KEY (department_id) REFERENCES departments (id) ON DELETE RESTRICT, CONSTRAINT ck_model_governance_state CHECK (state IN ('experimental','under_review','approved','deprecated','retired')), CONSTRAINT ck_model_governance_revision CHECK (revision > 0), CONSTRAINT ck_model_governance_card CHECK (jsonb_typeof(card) = 'object'), CONSTRAINT ck_model_governance_policy CHECK (jsonb_typeof(policy) = 'object'), CONSTRAINT ck_model_governance_digest CHECK (approved_digest IS NULL OR approved_digest ~ '^[0-9a-f]{64}$'), CONSTRAINT ck_model_governance_approval CHECK (state <> 'approved' OR (next_review IS NOT NULL AND approved_digest IS NOT NULL)))",
    "CREATE INDEX ix_model_governance_01 ON model_governance (model_version_id)",
    "CREATE INDEX ix_model_governance_02 ON model_governance (owner_id)",
    "CREATE INDEX ix_model_governance_03 ON model_governance (department_id)",
    "CREATE TABLE model_governance_events (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), governance_id UUID NOT NULL, actor_id UUID NOT NULL, revision INTEGER NOT NULL, action VARCHAR(64) NOT NULL, rationale TEXT NOT NULL, snapshot JSONB NOT NULL, CONSTRAINT pk_model_governance_events PRIMARY KEY (id), CONSTRAINT uq_model_governance_events_01 UNIQUE (governance_id, revision), CONSTRAINT fk_model_governance_events_01 FOREIGN KEY (governance_id) REFERENCES model_governance (id) ON DELETE RESTRICT, CONSTRAINT fk_model_governance_events_02 FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE RESTRICT, CONSTRAINT ck_model_governance_events_revision CHECK (revision > 0), CONSTRAINT ck_model_governance_events_snapshot CHECK (jsonb_typeof(snapshot) = 'object'))",
    "CREATE INDEX ix_model_governance_events_01 ON model_governance_events (governance_id)",
    "CREATE INDEX ix_model_governance_events_02 ON model_governance_events (actor_id)",
    "CREATE TABLE model_issues (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), governance_id UUID NOT NULL, owner_id UUID NOT NULL, opened_by_id UUID NOT NULL, closed_by_id UUID, kind VARCHAR(16) NOT NULL, severity VARCHAR(16) NOT NULL, status VARCHAR(16) NOT NULL, title VARCHAR(200) NOT NULL, details JSONB NOT NULL, due_date DATE NOT NULL, CONSTRAINT pk_model_issues PRIMARY KEY (id), CONSTRAINT fk_model_issues_01 FOREIGN KEY (governance_id) REFERENCES model_governance (id) ON DELETE RESTRICT, CONSTRAINT fk_model_issues_02 FOREIGN KEY (owner_id) REFERENCES users (id) ON DELETE RESTRICT, CONSTRAINT fk_model_issues_03 FOREIGN KEY (opened_by_id) REFERENCES users (id) ON DELETE RESTRICT, CONSTRAINT fk_model_issues_04 FOREIGN KEY (closed_by_id) REFERENCES users (id) ON DELETE RESTRICT, CONSTRAINT ck_model_issues_kind CHECK (kind IN ('risk','incident')), CONSTRAINT ck_model_issues_severity CHECK (severity IN ('low','moderate','high','critical')), CONSTRAINT ck_model_issues_status CHECK (status IN ('open','mitigating','resolved','accepted')), CONSTRAINT ck_model_issues_details CHECK (jsonb_typeof(details) = 'object'), CONSTRAINT ck_model_issues_closure CHECK ((status IN ('open','mitigating') AND closed_by_id IS NULL) OR (status IN ('resolved','accepted') AND closed_by_id IS NOT NULL AND closed_by_id <> owner_id AND closed_by_id <> opened_by_id AND (status <> 'accepted' OR kind = 'risk'))), CONSTRAINT ck_model_issues_title CHECK (length(trim(title)) BETWEEN 1 AND 200))",
    "CREATE INDEX ix_model_issues_01 ON model_issues (governance_id)",
    "CREATE INDEX ix_model_issues_02 ON model_issues (owner_id)",
    "CREATE INDEX ix_model_issues_03 ON model_issues (opened_by_id)",
    "CREATE INDEX ix_model_issues_04 ON model_issues (closed_by_id)",
    "REVOKE UPDATE, DELETE ON model_governance_events FROM risklens_app",
    "REVOKE DELETE ON model_governance, model_issues FROM risklens_app",
    "REVOKE ALL ON model_governance, model_governance_events, model_issues FROM risklens_reader",
)


def upgrade():
    op.execute("SET LOCAL lock_timeout = '3s'")
    for sql in DDL:
        op.execute(sql)


def downgrade():
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM model_governance) THEN
            RAISE EXCEPTION 'Governance history requires a reviewed retention plan';
        END IF;
    END $$""")
    for table in ("model_issues", "model_governance_events", "model_governance"):
        op.execute(f"DROP TABLE {table}")
