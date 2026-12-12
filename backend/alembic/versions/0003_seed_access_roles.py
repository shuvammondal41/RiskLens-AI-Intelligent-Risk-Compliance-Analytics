"""Seed the four supported roles separately from schema DDL."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO roles (code, name) VALUES
            ('admin', 'Administrator'),
            ('analyst', 'Risk analyst'),
            ('auditor', 'Independent auditor'),
            ('viewer', 'Read-only viewer')
        ON CONFLICT (code) DO NOTHING
    """)


def downgrade() -> None:
    # Referenced roles intentionally block rollback rather than deleting assignments.
    op.execute("DELETE FROM roles WHERE code IN ('admin','analyst','auditor','viewer')")
