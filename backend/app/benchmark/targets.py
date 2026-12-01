"""Only this invocation's locally generated disposable databases can be dropped."""

from contextlib import contextmanager
import os
import re
from uuid import uuid4

import sqlalchemy as sa
from psycopg import sql

from app.seed.loader import LOCAL_HOSTS

PREFIX = "researchhub_seed_bench_"


def validate_settings(settings):
    if settings.app_env != "testing" or settings.postgres_host not in LOCAL_HOSTS:
        raise ValueError("Benchmark setup requires testing mode and a local PostgreSQL endpoint")
    if settings.database_url.query or any(os.environ.get(key) for key in ("PGHOSTADDR", "PGSERVICE")):
        raise ValueError("Benchmark endpoint overrides are forbidden")


def validate_target(name):
    if not re.fullmatch(r"researchhub_seed_bench_[0-9a-f]{32}", name):
        raise ValueError("Not a generated benchmark database name")
    return name


def connect(settings, name, *, administrative=False):
    if not administrative:
        validate_target(name)
    return sa.create_engine(
        settings.database_url.set(database=name),
        isolation_level="AUTOCOMMIT" if administrative else "READ COMMITTED",
        hide_parameters=True,
        connect_args={"connect_timeout": 5, "options": "-c statement_timeout=60000 -c lock_timeout=5000"},
    )


def identity(db, name):
    validate_target(name)
    oid, actual = db.exec_driver_sql("""
        SELECT oid::text, datname FROM pg_database WHERE datname=current_database()
    """).one()
    if actual != name:
        raise ValueError("Benchmark connection resolved an unexpected database")
    return oid


@contextmanager
def target(settings, *, keep=False):
    validate_settings(settings)
    name = PREFIX + uuid4().hex
    validate_target(name)
    maintenance = connect(settings, "postgres", administrative=True)
    database = None
    created_oid = None
    try:
        with maintenance.connect() as db:
            if db.exec_driver_sql("SHOW server_version_num").scalar_one() != "180006":
                raise ValueError("Benchmark requires PostgreSQL 18.6")
            with db.connection.driver_connection.cursor() as cursor:
                cursor.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
            created_oid = db.exec_driver_sql("SELECT oid::text FROM pg_database WHERE datname=%s", (name,)).scalar_one()
        database = connect(settings, name)
        with database.connect() as db:
            if identity(db, name) != created_oid:
                raise ValueError("Database identity changed after creation")
        yield database, {"name": name, "oid": created_oid}
    finally:
        if database is not None:
            database.dispose()
        try:
            if created_oid is not None and not keep:
                with maintenance.connect() as db:
                    observed = db.exec_driver_sql("SELECT oid::text FROM pg_database WHERE datname=%s", (name,)).scalar()
                    if observed == created_oid:
                        with db.connection.driver_connection.cursor() as cursor:
                            cursor.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
        finally:
            maintenance.dispose()
