from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Event
from time import monotonic

import pytest
import sqlalchemy as sa

from app.seed.dataset import generate
from app.seed.loader import SeedError, run_seed
from app.seed.validation import validate_invariants

from .conftest import HEAD
from .support import (
    assert_inventory,
    inventory,
    reference_time,
    schema_snapshot,
    smoke_dataset,
)


def test_fresh_migration_smoke_seed_and_catalog_preservation(seed_database):
    with seed_database(migrate=False) as database:
        with database.engine.connect() as connection:
            assert sa.inspect(connection).get_table_names(schema="public") == []
        database.migrate()
        before = schema_snapshot(database)
        assert before["revision"] == [(HEAD,)]
        dataset = smoke_dataset(database)
        manifest = database.run(dataset)
        assert_inventory(database, dataset, manifest)
        assert schema_snapshot(database) == before
        assert database.run(dataset, validate_only=True)["outcome"] == "validated"


def test_reproducible_across_identity_offsets_and_different_seed(seed_database):
    with seed_database() as first, seed_database() as second, seed_database() as third:
        dataset = smoke_dataset(first)
        with second.engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE public.users ALTER COLUMN id RESTART WITH 5000")
        first_manifest = first.run(dataset)
        second_manifest = second.run(dataset)
        other = generate("smoke", dataset.seed + 1, dataset.reference_time)
        third_manifest = third.run(other)
        for database, generated, manifest in (
            (first, dataset, first_manifest), (second, dataset, second_manifest),
            (third, other, third_manifest),
        ):
            assert_inventory(database, generated, manifest)
        assert first_manifest["fingerprint"] == second_manifest["fingerprint"]
        assert first_manifest["distributions"] == second_manifest["distributions"]
        assert first_manifest["fingerprint"] != third_manifest["fingerprint"]
        with first.engine.connect() as a, second.engine.connect() as b, third.engine.connect() as c:
            assert a.scalar(sa.text("SELECT min(id) FROM users")) == 1
            assert b.scalar(sa.text("SELECT min(id) FROM users")) == 5000
            # At least one generated business field must change, beyond manifest seed metadata.
            query = sa.text("SELECT display_name FROM users ORDER BY id")
            assert a.scalars(query).all() != c.scalars(query).all()


def test_repeat_noop_and_same_counts_with_a_business_edit_refused(migrated_db):
    dataset = smoke_dataset(migrated_db)
    original = migrated_db.run(dataset)
    rerun = migrated_db.run(dataset)
    assert rerun["outcome"] == "unchanged"
    assert rerun["fingerprint"] == original["fingerprint"]
    assert inventory(migrated_db) == original["observed_counts"]
    with migrated_db.engine.begin() as connection:
        connection.execute(sa.text("""
            UPDATE projects SET summary = 'Edited locally after loading'
             WHERE id = (SELECT min(id) FROM projects)
        """))
    with pytest.raises(SeedError):
        migrated_db.run(dataset)
    with migrated_db.engine.connect() as connection:
        assert connection.scalar(sa.text("SELECT summary FROM projects ORDER BY id LIMIT 1")) == (
            "Edited locally after loading"
        )
    assert inventory(migrated_db) == original["observed_counts"]


@pytest.mark.parametrize("origin", ["unrelated", "partial"])
def test_nonempty_foreign_or_partial_dataset_refused_without_writes(migrated_db, origin):
    dataset = smoke_dataset(migrated_db)
    code = "unrelated_local_role" if origin == "unrelated" else dataset.rows["roles"][0]["code"]
    with migrated_db.engine.begin() as connection:
        connection.execute(sa.text("INSERT INTO roles (code) VALUES (:code)"), {"code": code})
    before = inventory(migrated_db)
    with pytest.raises(SeedError):
        migrated_db.run(dataset)
    assert inventory(migrated_db) == before
    with migrated_db.engine.connect() as connection:
        assert connection.scalars(sa.text("SELECT code FROM roles")).all() == [code]


def test_failure_before_commit_rolls_back_every_domain_table(migrated_db):
    dataset = smoke_dataset(migrated_db)

    def fail(connection):
        assert connection.scalar(sa.text("SELECT count(*) FROM applications")) > 0
        raise RuntimeError("Injected failure after seed writes")

    with pytest.raises(RuntimeError, match="Injected failure"):
        migrated_db.run(dataset, before_commit=fail)
    assert not any(inventory(migrated_db).values())
    assert_inventory(migrated_db, dataset, migrated_db.run(dataset))


def test_precommit_verification_rejects_a_mutated_seed_before_publishing(migrated_db):
    dataset = smoke_dataset(migrated_db)

    def edit_before_commit(connection):
        connection.execute(sa.text("""
            UPDATE users SET is_active = NOT is_active
             WHERE id = (SELECT min(id) FROM users)
        """))

    with pytest.raises(SeedError, match="differ from the expected logical dataset"):
        migrated_db.run(dataset, before_commit=edit_before_commit)
    assert not any(inventory(migrated_db).values())


def test_concurrent_loaders_serialize_first_commit_and_second_noop(migrated_db):
    dataset = smoke_dataset(migrated_db)
    mounted = Event()
    release = Event()
    first_pid = []

    def pause_first(connection):
        first_pid.append(connection.scalar(sa.text("SELECT pg_backend_pid()")))
        mounted.set()
        if not release.wait(10):
            raise TimeoutError("Test did not release the first seed transaction")

    observer_query = sa.text("""
        SELECT EXISTS (
            SELECT 1 FROM pg_stat_activity
             WHERE datname = current_database()
               AND :blocking_pid = ANY(pg_blocking_pids(pid))
        )
    """)
    with ThreadPoolExecutor(max_workers=2) as workers:
        a = workers.submit(migrated_db.run, dataset, before_commit=pause_first)
        try:
            assert mounted.wait(10), "First writer did not reach the commit barrier"
            b = workers.submit(migrated_db.run, dataset)
            with migrated_db.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as observer:
                deadline = monotonic() + 4
                while not observer.scalar(observer_query, {"blocking_pid": first_pid[0]}):
                    assert not b.done(), "Second writer finished without waiting for the first writer"
                    assert monotonic() < deadline, "PostgreSQL never reported the second writer blocked"
                    release.wait(0.02)
        finally:
            release.set()
        first = a.result(timeout=12)
        second = b.result(timeout=12)
    assert_inventory(migrated_db, dataset, first)
    assert second["outcome"] == "unchanged"
    assert first["fingerprint"] == second["fingerprint"]


@pytest.mark.parametrize("ref", [
    datetime(2000, 1, 1, tzinfo=timezone.utc),
    datetime(2099, 1, 1, tzinfo=timezone.utc),
], ids=["expired", "future"])
def test_invalid_reference_fails_before_committing_data(migrated_db, ref):
    with pytest.raises(SeedError, match="admission interval"):
        migrated_db.run(generate("smoke", 42, ref))
    assert not any(inventory(migrated_db).values())


def test_explicit_target_and_nonproduction_environment_required(migrated_db):
    dataset = smoke_dataset(migrated_db)
    with pytest.raises(SeedError):
        run_seed(migrated_db.engine, migrated_db.settings, "researchhub", dataset)
    with pytest.raises(SeedError, match="must both match"):
        run_seed(migrated_db.engine, migrated_db.settings, "researchhub_seed_other", dataset)
    settings = migrated_db.settings.model_copy(update={"app_env": "production"})
    with pytest.raises(SeedError):
        run_seed(migrated_db.engine, settings, migrated_db.name, dataset)
    assert not any(inventory(migrated_db).values())


def test_libpq_endpoint_overrides_refused_before_connecting(migrated_db, monkeypatch):
    dataset = smoke_dataset(migrated_db)
    with monkeypatch.context() as environment:
        environment.setenv("PGHOSTADDR", "192.0.2.1")
        with pytest.raises(SeedError, match="without endpoint overrides"):
            migrated_db.run(dataset)
    assert not any(inventory(migrated_db).values())


def test_prior_revision_is_refused_and_kept_empty(seed_database):
    with seed_database(migrate=False) as database:
        database.migrate("0010_work_integrity")
        dataset = smoke_dataset(database)
        with pytest.raises(SeedError, match="Apply Alembic head"):
            database.run(dataset)
        assert not any(inventory(database).values())
        with database.engine.connect() as connection:
            assert connection.scalar(sa.text("SELECT version_num FROM alembic_version")) == (
                "0010_work_integrity"
            )


def test_privacy_validation_detects_nonexample_address_after_a_clean_seed(migrated_db):
    dataset = smoke_dataset(migrated_db)
    migrated_db.run(dataset)
    with migrated_db.engine.connect() as connection:
        assert not any(validate_invariants(connection).values())
        connection.execute(sa.text("""
            UPDATE users SET email = 'unsafe@outside.invalid'
             WHERE id = (SELECT min(id) FROM users)
        """))
        assert validate_invariants(connection)["privacy_users"] == 1
        connection.rollback()


def test_scale_profile_multiplies_smoke_shapes_and_loads_validly(migrated_db):
    with migrated_db.engine.connect() as connection:
        reference = reference_time(connection)
    scaled = generate("scale", 42, reference, scale=2)
    smoke = generate("smoke", 42, reference)
    counts = {name: len(rows) for name, rows in scaled.final_rows().items()}
    for name in ("users", "projects", "tasks"):
        assert counts[name] == 2 * len(smoke.final_rows()[name])
    assert_inventory(migrated_db, scaled, migrated_db.run(scaled))
