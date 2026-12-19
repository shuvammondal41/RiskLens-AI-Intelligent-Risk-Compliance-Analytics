"""Dependency-free source inventory check; not evidence of PostgreSQL correctness."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def migration_ddl(filename="0002_enterprise_schema.py", variable="DDL") -> tuple[str, ...]:
    tree = ast.parse((ROOT / "backend/alembic/versions" / filename).read_text())
    assignment = next(
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == variable for target in node.targets)
    )
    return ast.literal_eval(assignment.value)


def test_source_schema_inventory() -> None:
    tables = {}
    source_fk_count = 0
    source_index_count = 0
    source_relationship_count = 0
    for path in (ROOT / "backend/app/modules").glob("*/models.py"):
        tree = ast.parse(path.read_text())
        for cls in [node for node in tree.body if isinstance(node, ast.ClassDef)]:
            assignment = next(
                node
                for node in cls.body
                if isinstance(node, ast.Assign)
                and any(
                    isinstance(target, ast.Name) and target.id == "__tablename__"
                    for target in node.targets
                )
            )
            table = ast.literal_eval(assignment.value)
            assert table not in tables
            tables[table] = cls
            source_fk_count += sum(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "ForeignKeyConstraint"
                for node in ast.walk(cls)
            )
            source_index_count += sum(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "Index"
                for node in ast.walk(cls)
            )
            source_relationship_count += sum(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "relationship"
                for node in ast.walk(cls)
            )
    ddl = (
        migration_ddl()
        + migration_ddl("0005_control_execution.py")
        + migration_ddl("0006_data_governance.py")
        + migration_ddl("0007_anomaly_scoring.py")
        + migration_ddl("0008_enterprise_risk.py")
        + migration_ddl("0009_audit_workflow.py")
        + migration_ddl("0010_authentication.py")
        + migration_ddl("0011_compliance_copilot.py")
        + migration_ddl("0012_ai_model_governance.py")
        + migration_ddl("0016_employee_identity_events.py")
        + migration_ddl("0017_report_snapshots.py")
    )
    created = [
        re.match(r"CREATE TABLE (\w+)", sql).group(1)
        for sql in ddl
        if sql.startswith("CREATE TABLE ")
    ]
    assert set(created) == set(tables) and len(created) == len(tables) == 64
    assert sum(sql.count("FOREIGN KEY (") for sql in ddl) == source_fk_count == 176
    assert source_relationship_count == 176
    dashboard = migration_ddl("0013_dashboard_indexes.py", "INDEXES")
    indexes = sum(sql.startswith("CREATE INDEX ") for sql in ddl)
    assert indexes + len(dashboard) == source_index_count == 196
    seen = set()
    for sql in ddl:
        if not sql.startswith("CREATE TABLE "):
            continue
        current = re.match(r"CREATE TABLE (\w+)", sql).group(1)
        assert set(re.findall(r"REFERENCES (\w+) ", sql)) <= seen
        seen.add(current)
        for identifier in re.findall(r"CONSTRAINT (\w+)", sql):
            assert len(identifier) <= 63, identifier
    dictionary = (ROOT / "DATA_DICTIONARY.md").read_text()
    assert set(re.findall(r"^## (\w+)$", dictionary, re.M)) == set(tables)
    assert (ROOT / "docs/database-er.mmd").read_text().count("--o{") == 176
    assert sum(sql.count(" UNIQUE (") for sql in ddl) == 88
    assert (
        sum(sql.count(" CHECK (") for sql in ddl) - sum("DROP CONSTRAINT ck_" in sql for sql in ddl)
        == 169
    )
    finding_enum = next(
        node
        for node in ast.parse((ROOT / "backend/app/core/enums.py").read_text()).body
        if isinstance(node, ast.ClassDef) and node.name == "FindingStatus"
    )
    status_width = max(
        len(ast.literal_eval(node.value))
        for node in finding_enum.body
        if isinstance(node, ast.Assign)
    )
    assert f"ALTER TABLE audit_findings ALTER COLUMN status TYPE VARCHAR({status_width})" in ddl
    sql = "\n".join(ddl)
    assert "NUMERIC(20,4)" in sql and "DOUBLE PRECISION" not in sql and "FLOAT" not in sql
    assert "risklens_guard_source_snapshot" in sql
    functions = [statement for statement in ddl if statement.startswith("CREATE FUNCTION ")]
    assert len(functions) == 3
    assert all(re.search(r"END;\s*\$\$$", statement) for statement in functions)


if __name__ == "__main__":
    test_source_schema_inventory()
    print("Source inventory passed: 64 tables, 176 FKs, 196 explicit indexes; not a DB test.")
