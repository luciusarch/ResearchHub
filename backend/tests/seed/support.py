from datetime import timedelta, timezone

import sqlalchemy as sa

from app.db import models  # noqa: F401 - register the domain tables
from app.db.session import Base
from app.seed.dataset import generate

DOMAIN_TABLES = set("""
    roles users user_roles skills user_skills recommendation_profiles
    opportunities projects project_members project_skills project_advisors
    milestones tasks research_resources mentor_sessions budgets expenses
    applications application_evaluations audit_logs
""".split())


def smoke_dataset(database, *, seed=42):
    with database.engine.connect() as connection:
        return generate("smoke", seed, reference_time(connection))


def reference_time(connection):
    now = connection.scalar(sa.text("SELECT clock_timestamp()"))
    return now.astimezone(timezone.utc).replace(microsecond=0) - timedelta(days=1)


def inventory(database):
    with database.engine.connect() as connection:
        actual_tables = set(sa.inspect(connection).get_table_names(schema="public"))
        assert actual_tables == DOMAIN_TABLES | {"alembic_version"}
        return {
            name: connection.scalar(
                sa.select(sa.func.count()).select_from(Base.metadata.tables[name])
            )
            for name in sorted(DOMAIN_TABLES)
        }


def assert_inventory(database, dataset, manifest):
    expected = {name: len(rows) for name, rows in dataset.final_rows().items()}
    assert expected.keys() == DOMAIN_TABLES
    assert manifest["expected_counts"] == manifest["observed_counts"] == expected
    assert inventory(database) == expected
    assert manifest["outcome"] == "loaded"
    assert manifest["validation"] and all(count == 0 for count in manifest["validation"].values())
    assert len(manifest["fingerprint"]) == 64


def schema_snapshot(database):
    # Capture definitions and trigger settings, excluding mutable sequence counters.
    with database.engine.connect() as connection:
        return {
            name: connection.execute(sa.text(query)).tuples().all()
            for name, query in {
                "columns": """
                    SELECT table_name, column_name, ordinal_position, data_type, is_nullable,
                           column_default, is_identity, identity_generation,
                           numeric_precision, numeric_scale
                      FROM information_schema.columns
                     WHERE table_schema = 'public'
                     ORDER BY table_name, ordinal_position
                """,
                "constraints": """
                    SELECT c.relname, p.conname, pg_get_constraintdef(p.oid), p.convalidated
                      FROM pg_constraint p JOIN pg_class c ON c.oid = p.conrelid
                     WHERE c.relnamespace = 'public'::regnamespace
                     ORDER BY c.relname, p.conname
                """,
                "indexes": """
                    SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'
                     ORDER BY indexname
                """,
                "triggers": """
                    SELECT c.relname, t.tgname, t.tgenabled, pg_get_triggerdef(t.oid)
                      FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
                     WHERE c.relnamespace = 'public'::regnamespace
                       AND NOT t.tgisinternal
                     ORDER BY c.relname, t.tgname
                """,
                "functions": """
                    SELECT oid::regprocedure::text, pg_get_functiondef(oid)
                      FROM pg_proc WHERE pronamespace = 'public'::regnamespace AND prokind = 'f'
                     ORDER BY oid::regprocedure::text
                """,
                "revision": "SELECT version_num FROM public.alembic_version ORDER BY version_num",
            }.items()
        }
