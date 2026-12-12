"""Establish the vector extension; domain tables arrive in phase 2."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM risklens_app")


def downgrade() -> None:
    # Keep the shared extension: dropping it could destroy future vector columns.
    pass
