import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.credentials import lookup
from app.auth.runtime import RuntimeIdentityError, check_identity
from app.benchmark.dataset import migrate, snapshot
from performance.test_migration import protected_catalog
from app.benchmark.measure import inventory, structure


def assert_denied(db, statement):
    with pytest.raises(DBAPIError) as error, db.begin_nested():
        db.exec_driver_sql(statement)
    assert error.value.orig.sqlstate == "42501"


def test_actual_logins_keep_raw_credentials_and_business_permissions_separate(auth_api):
    a = auth_api
    a.client()
    with a.app.state.engine.begin() as db:
        for statement in (
            "SELECT email FROM public.users", "SELECT password_hash FROM public.users",
            "SELECT user_id FROM rh_login.lookup_credential('synthetic@example.invalid')",
            "ALTER TABLE public.users DISABLE ROW LEVEL SECURITY",
            "CREATE TABLE public.auth_should_be_denied (id bigint)",
            "DELETE FROM public.audit_logs",
        ):
            assert_denied(db, statement)
        db.exec_driver_sql("SET LOCAL row_security = off")
        assert_denied(db, "SELECT id FROM public.users")
    with a.app.state.credentials_engine.begin() as db:
        for statement in (
            "SELECT id FROM public.projects", "SELECT amount FROM public.expenses", "SELECT id FROM public.audit_logs",
            "SELECT id, password_hash FROM public.users",
            "SET ROLE rh_credential_owner", "SET ROLE rh_owner",
        ):
            assert_denied(db, statement)
        db.exec_driver_sql("CREATE TEMP TABLE users (id bigint, email text, password_hash text, is_active boolean)")
        db.exec_driver_sql("INSERT INTO pg_temp.users VALUES (1, 'http-fixture@example.invalid', 'decoy', true)")
        assert lookup(db, a.email).user_id == a.user
        assert db.exec_driver_sql("SELECT user_id FROM rh_login.lookup_credential(NULL)").all() == []
        assert db.execute(text("SELECT user_id FROM rh_login.lookup_credential(:email)"), {"email":"x"*321}).all() == []
        columns = db.execute(text("SELECT * FROM rh_login.lookup_credential(:email)"), {"email":a.email}).keys()
        assert list(columns) == ["user_id", "password_hash"]
    with a.db.connect() as db:
        with pytest.raises(RuntimeIdentityError):
            check_identity(db,"rh_app")
        assert db.exec_driver_sql("""
            SELECT count(*) FROM pg_catalog.pg_proc AS p
            CROSS JOIN LATERAL pg_catalog.aclexplode(
              coalesce(p.proacl, pg_catalog.acldefault('f', p.proowner))) AS acl
            WHERE p.pronamespace='rh_login'::regnamespace AND acl.grantee=0 AND acl.privilege_type='EXECUTE'
        """).scalar_one() == 0
        db.exec_driver_sql("SET LOCAL ROLE rh_observer")
        assert_denied(db, "SELECT user_id FROM rh_login.lookup_credential('synthetic@example.invalid')")
    print("RH012_SECURITY app_raw=42501 app_lookup=42501 ddl=42501 audit_write=42501 reader_business=42501 "
          "owner_assumption=42501 observer_lookup=42501 public_execute=false temp_shadow=false bootstrap_rejected=true")


def test_authentication_migration_round_trip_preserves_business_and_cluster_roles(auth_api):
    a = auth_api
    with a.db.begin() as db:
        original = snapshot(db)
        indexes = structure(inventory(db))
        catalog = protected_catalog(db)
        initial_audit = db.exec_driver_sql("SELECT count(*) FROM public.audit_logs").scalar_one()
        assert len(indexes) == 33
        assert len(catalog[1]) == 71 and len(catalog[3]) == 9
        assert db.exec_driver_sql("""
            SELECT count(*) FROM pg_catalog.pg_class
            WHERE relnamespace='public'::regnamespace AND relkind='r' AND relrowsecurity AND relforcerowsecurity
        """).scalar_one() == 20
    for revision, downgrade in (
        ("0021_performance_indexes", True), ("0022_authentication_access", False),
        ("0021_performance_indexes", True), ("0022_authentication_access", False),
    ):
        with a.db.connect() as db:
            migrate(db, revision, downgrade=downgrade)
        with a.db.begin() as db:
            assert snapshot(db) == original and structure(inventory(db)) == indexes
            assert db.exec_driver_sql("SELECT count(*) FROM public.audit_logs").scalar_one() == initial_audit
            current = protected_catalog(db)
            policies = catalog[1] if not downgrade else [
                row for row in catalog[1] if row[1] != "rh_credential_active"
            ]
            assert current[1] == policies
            assert current[:1] + current[2:] == catalog[:1] + catalog[2:]
            assert db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == revision
            assert db.exec_driver_sql("""
                SELECT count(*) FROM pg_catalog.pg_roles
                WHERE rolname IN ('rh_credential_reader','rh_credential_owner')
            """).scalar_one() == 2
            assert db.exec_driver_sql("""
                SELECT pg_catalog.has_column_privilege('rh_credential_owner','public.users','password_hash','SELECT')
            """).scalar_one() is not downgrade
            assert (db.exec_driver_sql("SELECT to_regnamespace('rh_login')").scalar_one() is None) is downgrade
    print("RH012_SECURITY lifecycle=0021-0022-0021-0022 fingerprint_preserved=true indexes=33 force_rls=20 policies=71")
