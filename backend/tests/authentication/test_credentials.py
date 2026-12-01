import secrets

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.credentials import lookup, verify
from app.auth.passwords import hash_password
from app.benchmark.dataset import migrate


def test_credential_function_returns_only_active_exact_email_match(disposable_postgres):
    with disposable_postgres("rh012_credentials_") as engine:
        with engine.connect() as db:
            migrate(db, "0022_authentication_access")
        password = secrets.token_urlsafe()
        with engine.begin() as db:
            statement = text("""
                INSERT INTO public.users(email, display_name, password_hash, is_active, created_at)
                VALUES (:email, 'Synthetic credential fixture', :encoded, :active, pg_catalog.clock_timestamp()) RETURNING id
            """)
            active = db.scalar(statement, {"email": "Test@EXAMPLE.invalid", "encoded": hash_password(password), "active": True})
            db.execute(statement, {"email": "inactive@example.invalid", "encoded": hash_password(password), "active": False})
            db.exec_driver_sql("SET LOCAL ROLE rh_credential_reader")
            record = lookup(db, "  test@example.invalid  ")
            assert record is not None and record.user_id == active
            assert verify(record, password) == active
            assert verify(record, secrets.token_urlsafe()) is None
            assert lookup(db, "inactive@example.invalid") is None
            assert lookup(db, "missing@example.invalid") is None
            assert lookup(db, "a" * 321) is None
            with pytest.raises(DBAPIError) as failure, db.begin_nested():
                db.exec_driver_sql("SELECT id FROM public.projects")
            assert failure.value.orig.sqlstate == "42501"


def test_demo_provisioning_works_on_empty_migrated_database(disposable_postgres, monkeypatch, capsys):
    import sys

    from app.auth import provision_demo
    from app.core.config import Settings

    with disposable_postgres("researchhub_auth_demo_") as engine:
        with engine.connect() as db:
            migrate(db, "0022_authentication_access")
        password = secrets.token_urlsafe(24)
        monkeypatch.setattr(sys, "argv", ["provision_demo", "--database", engine.url.database])
        monkeypatch.setattr(provision_demo, "getpass", lambda _: password)
        monkeypatch.setattr(provision_demo, "Settings", lambda: Settings(postgres_db=engine.url.database))
        provision_demo.main()
        capture = capsys.readouterr()
        assert "Provisioned synthetic student" in capture.out and password not in capture.out
        with engine.begin() as db:
            assert db.exec_driver_sql("SELECT code FROM public.roles").scalars().all() == ["student"]
            db.exec_driver_sql("SET LOCAL ROLE rh_credential_reader")
            assert verify(lookup(db, "auth-demo@example.invalid"), password) is not None
