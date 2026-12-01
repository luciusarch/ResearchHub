from contextlib import ExitStack
from datetime import timedelta
import json
from types import SimpleNamespace
import secrets

from fastapi.testclient import TestClient
from psycopg import sql
from pydantic import SecretStr
import pytest
from sqlalchemy import text

from app.benchmark.dataset import migrate
from app.core.config import Settings
from app.db.session import build_engine
from app.main import create_app
from app.auth.passwords import hash_password
from app.seed.dataset import generate
from app.seed.loader import run_seed


ROLES = ("rh_app", "rh_credential_reader")


@pytest.fixture(scope="module")
def disposable_login_passwords():
    settings = Settings()
    if settings.app_env != "testing":
        pytest.fail("Use the isolated PostgreSQL testing environment.")
    engine = build_engine(settings)
    passwords = {role: secrets.token_urlsafe(32) for role in ROLES}

    def configure(db, active):
        with db.connection.driver_connection.cursor() as cur:
            for role in ROLES:
                if active:
                    cur.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                        sql.Identifier(role), sql.Literal(passwords[role])
                    ))
                else:
                    cur.execute(sql.SQL("ALTER ROLE {} NOLOGIN PASSWORD NULL").format(sql.Identifier(role)))

    try:
        with engine.connect() as lock_db:
            lock_db.exec_driver_sql("SELECT pg_catalog.pg_advisory_lock(714091, 12)")
            lock_db.rollback()
            with engine.begin() as db:
                safe = db.execute(text("""
                    SELECT count(*) FROM pg_catalog.pg_authid
                    WHERE rolname IN ('rh_app','rh_credential_reader')
                      AND NOT rolcanlogin AND rolpassword IS NULL
                """)).scalar_one()
                if safe != 2:
                    pytest.fail("Authentication tests require unconfigured roles in an isolated test cluster.")
                configure(db, active=True)
            try:
                yield passwords
            finally:
                with engine.begin() as db:
                    configure(db, active=False)
    finally:
        engine.dispose()


@pytest.fixture
def auth_api(disposable_postgres, disposable_login_passwords, request, monkeypatch):
    deployment_port = getattr(request, "param", None)
    if deployment_port is not None:
        monkeypatch.setenv("ALLOWED_ORIGINS", json.dumps([
            f"http://localhost:{deployment_port}", f"http://127.0.0.1:{deployment_port}",
        ]))
    with disposable_postgres("researchhub_seed_rh012_") as db_engine:
        with db_engine.connect() as db:
            migrate(db, "0014_business_functions")
            reference = db.exec_driver_sql("SELECT clock_timestamp()").scalar_one() - timedelta(hours=1)
        settings = Settings(
            postgres_db=db_engine.url.database,
            allowed_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        )
        manifest = run_seed(db_engine, settings, settings.postgres_db, generate("smoke", 42, reference),
                            regression_baseline=True)
        with db_engine.connect() as db:
            migrate(db, "0022_authentication_access")
        password = f" {secrets.token_urlsafe(32)} "
        email = "http-fixture@example.invalid"
        with db_engine.begin() as db:
            insert = text("""
                INSERT INTO public.users(email, display_name, password_hash, is_active, created_at)
                VALUES (:email, 'Synthetic HTTP Actor', :encoded, :active, clock_timestamp()) RETURNING id
            """)
            valid = hash_password(password)
            user = db.scalar(insert, {"email": email, "encoded": valid, "active": True})
            db.execute(insert, {"email": "inactive-http@example.invalid", "encoded": valid, "active": False})
            db.execute(insert, {"email": "bad-hash-http@example.invalid", "encoded": "invalid", "active": True})
            db.execute(text("""
                INSERT INTO public.user_roles(user_id, role_id)
                SELECT :user_id, id FROM public.roles WHERE code='student'
            """), {"user_id": user})
        signing = secrets.token_urlsafe(32)
        settings = settings.model_copy(update={
            "postgres_user": "rh_app",
            "postgres_password": SecretStr(disposable_login_passwords["rh_app"]),
            "auth_credentials_password": SecretStr(disposable_login_passwords["rh_credential_reader"]),
            "auth_signing_key": SecretStr(signing),
            "auth_enabled": True,
            "postgres_pool_size": 1,
            "postgres_max_overflow": 0,
        })
        app = create_app(settings)
        with ExitStack() as stack:
            yield SimpleNamespace(app=app, db=db_engine, settings=settings, user=user, email=email,
                                  password=password, manifest=manifest,
                                  client=lambda: stack.enter_context(TestClient(app, raise_server_exceptions=False)))
