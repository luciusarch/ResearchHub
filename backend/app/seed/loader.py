"""Load or verify synthetic data in an explicitly selected local seed database."""

from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from itertools import groupby
import json
import os
import re

import sqlalchemy as sa

from app.db import models  # noqa: F401 -- register the domain tables
from app.db.session import Base
from app.seed.dataset import GENERATOR_VERSION, TABLES as SEED_TABLE_ORDER, Dataset
from app.seed.validation import distributions, validate_invariants

HEAD = "0031_observatory_revision_read"
REGRESSION_REVISION = "0014_business_functions"
LOCAL_HOSTS = {"db", "localhost", "127.0.0.1", "::1"}
TARGET_NAME = re.compile(r"researchhub_seed_[a-z0-9_]+")
# The generator order also represents business dependencies outside the FK
# graph. For example, an application requires an existing active leader.
TABLES = tuple(Base.metadata.tables[name] for name in SEED_TABLE_ORDER)
# Database-managed command metadata is outside the historical business fingerprint.
COMMAND_METADATA = {
    "research_resources": {"edit_version"},
    "mentor_sessions": {"session_version", "changed_at"},
}
SEED_COLUMNS = {
    table.name: tuple(column for column in table.columns
                      if column.name not in COMMAND_METADATA.get(table.name, ()))
    for table in TABLES
}
LOCK_LIST = ", ".join(f'public."{table.name}"' for table in sorted(TABLES, key=lambda t: t.name))


class SeedError(ValueError):
    """A safe diagnostic for refusing or failing a seed operation."""


def _identity_source(column):
    if column.identity is not None:
        return column.table.name
    sources = {_identity_source(fk.column) for fk in column.foreign_keys}
    if len(sources) > 1:
        raise RuntimeError(f"Inconsistent identity mapping for {column}")
    return next(iter(sources), None)


IDENTITY_COLUMNS = {
    table.name: {
        column.name: source
        for column in table.columns
        if (source := _identity_source(column)) is not None
    }
    for table in TABLES
}


def _translate(table, row, identities):
    references = IDENTITY_COLUMNS[table.name]
    return {
        key: identities[references[key]][value] if key in references and value is not None else value
        for key, value in row.items()
    }


def _iso(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _json_scalar(value):
    if isinstance(value, datetime):
        return _iso(value)
    if isinstance(value, Decimal):
        fixed = format(value, "f")
        return fixed.rstrip("0").rstrip(".") if "." in fixed else fixed
    raise TypeError(f"Unsupported seed value type: {type(value).__name__}")


def fingerprint(rows):
    """Hash all business fields and relationships in logical PK order."""
    if rows.keys() != Base.metadata.tables.keys():
        raise SeedError("The dataset must describe all 20 domain tables.")
    canonical = {}
    for table in TABLES:
        names = [column.name for column in SEED_COLUMNS[table.name]]
        allowed_names = set(names)
        keys = tuple(table.primary_key.columns.keys())
        records = rows[table.name]
        if any(record.keys() - allowed_names for record in records):
            raise SeedError(f"The dataset has an unexpected column in {table.name}.")
        ordered = sorted(records, key=lambda row: tuple(row[key] for key in keys))
        canonical[table.name] = [[row.get(name) for name in names] for row in ordered]
    document = json.dumps(
        canonical, default=_json_scalar, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    )
    return sha256(document.encode("utf-8")).hexdigest()


def _counts(rows):
    return {name: len(records) for name, records in sorted(rows.items())}


def describe(dataset: Dataset):
    """Construct the deterministic part of a manifest without DB access."""
    rows = dataset.final_rows()
    counts = _counts(rows)
    return {
        "profile": dataset.profile,
        "generator_version": GENERATOR_VERSION,
        "seed": dataset.seed,
        "scale": dataset.scale,
        "reference_time": _iso(dataset.reference_time),
        "load_interval": {"opens_at": _iso(dataset.opens_at), "closes_at_exclusive": _iso(dataset.closes_at)},
        "fingerprint": fingerprint(rows),
        "expected_counts": counts,
        "intentionally_empty_tables": [name for name, count in counts.items() if count == 0],
        "fixtures": dataset.fixtures,
    }


def _confirm_target(engine, settings, target):
    if settings.app_env not in {"development", "testing"}:
        raise SeedError("Seed operations require development or testing mode.")
    if target is None or not TARGET_NAME.fullmatch(target) or len(target) > 63:
        raise SeedError("Choose a separate database named researchhub_seed_<name> with --target.")
    if target != settings.postgres_db or target != engine.url.database:
        raise SeedError("POSTGRES_DB and the connection database must both match --target.")
    if settings.postgres_host not in LOCAL_HOSTS or engine.url.host != settings.postgres_host:
        raise SeedError("Seed operations require the Compose database host or a local loopback host.")
    if engine.url.query or any(os.environ.get(name) for name in ("PGHOSTADDR", "PGSERVICE")):
        raise SeedError("Seed operations require a direct connection without endpoint overrides.")


def _lock_and_check(connection, target, expected_revision):
    connection.exec_driver_sql("SET LOCAL search_path = pg_catalog, public, pg_temp")
    connection.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
    connection.exec_driver_sql("SET LOCAL row_security = off")
    connection.exec_driver_sql("SET LOCAL lock_timeout = '10s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout = 0")

    if connection.scalar(sa.text("SELECT current_database()")) != target:
        raise SeedError("The server database does not match --target.")
    if connection.scalar(sa.text("SHOW server_version_num")) != "180006":
        raise SeedError("Seed operations require PostgreSQL 18.6.")
    if connection.scalar(sa.text("SELECT to_regclass('public.alembic_version')")) is None:
        raise SeedError(f"Apply Alembic head {HEAD} in the target database before seeding.")
    # Conflicts with ordinary DML and other seeders. Lock the revision
    # table too, so the head is checked under the same write barrier.
    connection.exec_driver_sql(
        f"LOCK TABLE {LOCK_LIST}, public.alembic_version IN SHARE ROW EXCLUSIVE MODE"
    )
    revisions = connection.execute(sa.text("SELECT version_num FROM public.alembic_version")).scalars()
    if list(revisions) != [expected_revision]:
        raise SeedError(f"Apply Alembic head {HEAD} in the target database before seeding.")

    public_tables = set(connection.execute(sa.text("""
        SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public'
    """)).scalars())
    if public_tables != set(Base.metadata.tables) | {"alembic_version"}:
        raise SeedError("The target database does not have the expected domain table inventory.")


def _snapshot(connection, expected_counts, *, allow_empty=False):
    records = {
        table.name: connection.execute(sa.select(sa.func.count()).select_from(table)).scalar_one()
        for table in TABLES
    }
    if not any(records.values()) and allow_empty:
        return None
    if records != expected_counts:
        raise SeedError("The target must be empty or contain the same complete dataset.")

    database_rows = {}
    identities = {}
    for table in TABLES:
        if records[table.name] == 0:
            database_rows[table.name] = []
            continue
        observed = [
            dict(row) for row in connection.execute(
                sa.select(*SEED_COLUMNS[table.name]).order_by(*table.primary_key.columns)
            ).mappings()
        ]
        database_rows[table.name] = observed
        if "id" in table.c and table.c.id.identity is not None:
            identities[table.name] = {row["id"]: logical for logical, row in enumerate(observed, 1)}
    return {
        table.name: [_translate(table, row, identities) for row in database_rows[table.name]]
        for table in TABLES
    }


def _insert_rows(connection, dataset):
    identities = {}
    for table in TABLES:
        records = dataset.rows[table.name]
        if not records:
            continue
        if "id" not in table.c or table.c.id.identity is None:
            translated = [_translate(table, row, identities) for row in records]
            # SQLAlchemy executemany expects all records in a batch to bind
            # the same columns. Optional omissions do not affect ordering.
            for _, batch in groupby(translated, key=lambda row: frozenset(row)):
                connection.execute(table.insert(), list(batch))
            continue

        ordered = sorted(records, key=lambda row: row["id"])
        if [row["id"] for row in ordered] != list(range(1, len(ordered) + 1)):
            raise SeedError(f"Logical identities must be consecutive in {table.name}.")
        translated = [
            _translate(table, {key: value for key, value in row.items() if key != "id"}, identities)
            for row in ordered
        ]
        physical = []
        insert = table.insert().returning(table.c.id, sort_by_parameter_order=True)
        for _, batch in groupby(translated, key=lambda row: frozenset(row)):
            physical.extend(connection.execute(insert, list(batch)).scalars())
        identities[table.name] = dict(enumerate(physical, 1))

    for change in dataset.changes:
        table = Base.metadata.tables[change.table]
        values = _translate(table, change.values, identities)
        connection.execute(
            table.update().where(table.c.id == identities[table.name][change.id]).values(**values)
        )
    connection.exec_driver_sql("SET CONSTRAINTS ALL IMMEDIATE")


def _verify(connection, rows, expected_fingerprint, *, historical_schema):
    if fingerprint(rows) != expected_fingerprint:
        raise SeedError("The target contents differ from the expected logical dataset.")
    violations = validate_invariants(connection, historical_schema=historical_schema)
    failed = sorted(name for name, count in violations.items() if count)
    if failed:
        raise SeedError("Seed invariant checks failed: " + ", ".join(failed))
    return violations


def run_seed(
    engine, settings, target, dataset: Dataset, *,
    validate_only=False, before_commit=None, regression_baseline=False,
):
    """Atomically load an empty target, or verify an existing complete dataset."""
    _confirm_target(engine, settings, target)
    if regression_baseline and settings.app_env != "testing":
        raise SeedError("The historical regression revision requires testing mode.")
    expected_revision = REGRESSION_REVISION if regression_baseline else HEAD
    manifest = describe(dataset)
    expected_counts = manifest["expected_counts"]
    expected_fingerprint = manifest["fingerprint"]

    with engine.connect().execution_options(isolation_level="READ COMMITTED") as connection:
        with connection.begin():
            _lock_and_check(connection, target, expected_revision)
            rows = _snapshot(connection, expected_counts, allow_empty=not validate_only)
            if rows is None:
                now = connection.scalar(sa.text("SELECT clock_timestamp()"))
                if not dataset.opens_at <= now < dataset.closes_at:
                    raise SeedError("Server time is outside the dataset admission interval.")
                _insert_rows(connection, dataset)
                if before_commit is not None:
                    before_commit(connection)
                rows = _snapshot(connection, expected_counts)
                outcome = "loaded"
            else:
                outcome = "validated" if validate_only else "unchanged"
            _verify(connection, rows, expected_fingerprint, historical_schema=regression_baseline)

    # Reacquire locks in a new transaction and compare the committed contents.
    with engine.connect().execution_options(isolation_level="READ COMMITTED") as connection:
        with connection.begin():
            _lock_and_check(connection, target, expected_revision)
            rows = _snapshot(connection, expected_counts)
            manifest.update(
                outcome=outcome,
                postgresql_version=connection.scalar(sa.text("SHOW server_version")),
                alembic_revision=expected_revision,
                observed_counts=_counts(rows),
                validation=_verify(connection, rows, expected_fingerprint, historical_schema=regression_baseline),
                distributions=distributions(connection),
            )
    return manifest
