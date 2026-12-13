# ruff: noqa: E501
"""Revocable sessions, one-use refresh hashes and PostgreSQL login counters."""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

DDL = (
    "ALTER TABLE users ADD COLUMN is_demo BOOLEAN DEFAULT false NOT NULL",
    "CREATE TABLE auth_sessions (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), user_id UUID NOT NULL, csrf_hash VARCHAR(64) NOT NULL, expires_at TIMESTAMPTZ NOT NULL, revoked_at TIMESTAMPTZ, CONSTRAINT pk_auth_sessions PRIMARY KEY (id), CONSTRAINT fk_auth_sessions_01 FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE RESTRICT, CONSTRAINT ck_auth_sessions_expiry CHECK (expires_at > created_at), CONSTRAINT ck_auth_sessions_csrf_hash CHECK (csrf_hash ~ '^[0-9a-f]{64}$'))",
    "CREATE INDEX ix_auth_sessions_01 ON auth_sessions (user_id)",
    "CREATE TABLE refresh_tokens (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), session_id UUID NOT NULL, token_hash VARCHAR(64) NOT NULL, expires_at TIMESTAMPTZ NOT NULL, used_at TIMESTAMPTZ, CONSTRAINT pk_refresh_tokens PRIMARY KEY (id), CONSTRAINT fk_refresh_tokens_01 FOREIGN KEY (session_id) REFERENCES auth_sessions (id) ON DELETE RESTRICT, CONSTRAINT uq_refresh_tokens_hash UNIQUE (token_hash), CONSTRAINT ck_refresh_tokens_expiry CHECK (expires_at > created_at), CONSTRAINT ck_refresh_tokens_token_hash CHECK (token_hash ~ '^[0-9a-f]{64}$'))",
    "CREATE INDEX ix_refresh_tokens_01 ON refresh_tokens (session_id)",
    "CREATE TABLE login_buckets (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), bucket_key VARCHAR(64) NOT NULL, attempts INTEGER NOT NULL, expires_at TIMESTAMPTZ NOT NULL, CONSTRAINT pk_login_buckets PRIMARY KEY (id), CONSTRAINT uq_login_buckets_key UNIQUE (bucket_key), CONSTRAINT ck_login_buckets_attempts CHECK (attempts > 0), CONSTRAINT ck_login_buckets_bucket_key CHECK (bucket_key ~ '^[0-9a-f]{64}$'))",
    "CREATE INDEX ix_login_buckets_expiry ON login_buckets (expires_at)",
    "UPDATE roles SET name = CASE code WHEN 'admin' THEN 'Administrator' WHEN 'analyst' THEN 'Risk Analyst' WHEN 'auditor' THEN 'Internal Auditor' WHEN 'viewer' THEN 'Executive Viewer' END WHERE code IN ('admin','analyst','auditor','viewer')",
)


def upgrade():
    for sql in DDL:
        op.execute(sql)


def downgrade():
    # Never silently discard session replay evidence or turn demo users into production users.
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM auth_sessions) OR EXISTS (SELECT 1 FROM users WHERE is_demo) THEN
            RAISE EXCEPTION 'Authentication history/demo identities require a reviewed retention plan';
        END IF;
    END $$""")
    op.execute("DROP TABLE login_buckets")
    op.execute("DROP TABLE refresh_tokens")
    op.execute("DROP TABLE auth_sessions")
    op.execute("ALTER TABLE users DROP COLUMN is_demo")
    op.execute(
        "UPDATE roles SET name = CASE code WHEN 'admin' THEN 'Administrator' WHEN 'analyst' THEN 'Risk analyst' WHEN 'auditor' THEN 'Independent auditor' WHEN 'viewer' THEN 'Read-only viewer' END WHERE code IN ('admin','analyst','auditor','viewer')"
    )
