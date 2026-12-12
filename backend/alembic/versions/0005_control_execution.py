# ruff: noqa: E501
"""Control execution fingerprints, employee bank tokens and append-only exception reviews."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

DDL = (
    "ALTER TABLE employees ADD COLUMN bank_account_token VARCHAR(160)",
    "ALTER TABLE control_execution_runs ADD COLUMN fingerprint VARCHAR(64)",
    "ALTER TABLE control_execution_runs ADD CONSTRAINT uq_control_execution_runs_fingerprint UNIQUE (fingerprint)",
    """CREATE TABLE control_exception_reviews (
        id UUID NOT NULL DEFAULT gen_random_uuid(),
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        dataset_id UUID NOT NULL,
        violation_id UUID NOT NULL,
        reviewer_id UUID NOT NULL,
        decision VARCHAR(30) NOT NULL,
        rationale TEXT NOT NULL,
        CONSTRAINT pk_control_exception_reviews PRIMARY KEY (id),
        CONSTRAINT fk_control_reviews_violation FOREIGN KEY (dataset_id, violation_id)
            REFERENCES control_violations (dataset_id, id) ON DELETE RESTRICT,
        CONSTRAINT fk_control_reviews_reviewer FOREIGN KEY (reviewer_id)
            REFERENCES users (id) ON DELETE RESTRICT,
        CONSTRAINT ck_control_exception_reviews_decision CHECK (decision IN ('confirmed', 'dismissed', 'needs_information')),
        CONSTRAINT ck_control_exception_reviews_rationale CHECK (length(trim(rationale)) BETWEEN 1 AND 2000)
    )""",
    "CREATE INDEX ix_control_reviews_violation ON control_exception_reviews (dataset_id, violation_id, created_at)",
    "CREATE INDEX ix_control_reviews_reviewer ON control_exception_reviews (reviewer_id)",
    "REVOKE UPDATE, DELETE ON control_exception_reviews FROM risklens_app",
)


def upgrade():
    for sql in DDL:
        op.execute(sql)


def downgrade():
    op.execute("DROP TABLE control_exception_reviews")
    op.execute(
        "ALTER TABLE control_execution_runs DROP CONSTRAINT uq_control_execution_runs_fingerprint"
    )
    op.execute("ALTER TABLE control_execution_runs DROP COLUMN fingerprint")
    op.execute("ALTER TABLE employees DROP COLUMN bank_account_token")
