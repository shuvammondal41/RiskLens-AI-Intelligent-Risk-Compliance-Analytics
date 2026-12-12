# ruff: noqa: E501
"""Allow scoped synthetic reset only with migration-owner authority and a local dataset token."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

UPGRADE_SQL = (
    """CREATE OR REPLACE FUNCTION risklens_freeze_ready_snapshot() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    IF OLD.status = 'ready' AND NOT (current_user = 'risklens_owner'
       AND coalesce(current_setting('risklens.reset_dataset', true), '') = OLD.id::text) THEN
        RAISE EXCEPTION 'Ready snapshots are immutable' USING ERRCODE = '55000';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END; $$""",
    """CREATE OR REPLACE FUNCTION risklens_guard_source_snapshot() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE
    old_dataset uuid;
    new_dataset uuid;
    snapshot record;
BEGIN
    IF TG_OP <> 'INSERT' THEN old_dataset = OLD.dataset_id; END IF;
    IF TG_OP <> 'DELETE' THEN new_dataset = NEW.dataset_id; END IF;
    FOR snapshot IN
        SELECT id, status FROM public.dataset_generation_runs
        WHERE id IN (old_dataset, new_dataset) ORDER BY id FOR SHARE
    LOOP
        IF snapshot.status = 'ready' AND NOT (current_user = 'risklens_owner'
           AND coalesce(current_setting('risklens.reset_dataset', true), '') = snapshot.id::text) THEN
            RAISE EXCEPTION 'Ready source records are immutable' USING ERRCODE = '55000';
        END IF;
    END LOOP;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END; $$""",
)

DOWNGRADE_SQL = (
    """CREATE OR REPLACE FUNCTION risklens_freeze_ready_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'ready' THEN
        RAISE EXCEPTION 'Ready snapshots are immutable' USING ERRCODE = '55000';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END; $$""",
    """CREATE OR REPLACE FUNCTION risklens_guard_source_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    old_dataset uuid;
    new_dataset uuid;
    snapshot record;
BEGIN
    IF TG_OP <> 'INSERT' THEN old_dataset = OLD.dataset_id; END IF;
    IF TG_OP <> 'DELETE' THEN new_dataset = NEW.dataset_id; END IF;
    FOR snapshot IN
        SELECT status FROM dataset_generation_runs
        WHERE id IN (old_dataset, new_dataset) ORDER BY id FOR SHARE
    LOOP
        IF snapshot.status = 'ready' THEN
            RAISE EXCEPTION 'Ready source records are immutable' USING ERRCODE = '55000';
        END IF;
    END LOOP;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END; $$""",
)


def upgrade() -> None:
    for statement in UPGRADE_SQL:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_SQL:
        op.execute(statement)
