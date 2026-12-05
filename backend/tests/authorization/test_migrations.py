from datetime import timedelta

import pytest
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.seed.dataset import generate
from app.seed.loader import HEAD, run_seed
from .conftest import BASELINE, ROOT, migrate


def revision(connection):
    return connection.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one()


def public_inventory(connection):
    return (
        connection.exec_driver_sql("""
            SELECT c.relname, c.relkind, c.relowner, c.relrowsecurity, c.relforcerowsecurity, c.reloptions,
                   CASE WHEN c.relkind = 'v' THEN pg_get_viewdef(c.oid) END
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind IN ('r', 'S', 'v') ORDER BY c.relname
        """).all(),
        connection.exec_driver_sql("""
            SELECT p.proname, p.proowner, p.prosecdef, p.proconfig, p.proacl, p.prosrc
            FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'public' ORDER BY p.proname
        """).all(),
        connection.exec_driver_sql("""
            SELECT t.tgrelid, t.tgname, pg_get_triggerdef(t.oid)
            FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
            WHERE c.relnamespace = 'public'::regnamespace AND NOT t.tgisinternal
            ORDER BY t.tgrelid, t.tgname
        """).all(),
    )


def test_forward_preserves_dataset_and_exact_historical_rollback(disposable_postgres):
    with disposable_postgres("researchhub_seed_rh009_life_") as engine:
        settings = Settings(postgres_db=engine.url.database)
        with engine.connect() as db:
            migrate(db, BASELINE)
            before = public_inventory(db)
            reference = db.exec_driver_sql("SELECT clock_timestamp()").scalar_one() - timedelta(hours=1)
        dataset = generate("smoke", 42, reference)
        seeded = run_seed(engine, settings, settings.postgres_db, dataset, regression_baseline=True)
        with engine.connect() as db:
            migrate(db)
            assert revision(db) == HEAD
            after = public_inventory(db)
            assert [r for r in after[2] if not r[1].startswith(("rh010_", "rh020_", "rh023_"))] == before[2]
            assert {r[1] for r in after[2] if r[1].startswith("rh010_")} == {
                "rh010_append_only", "rh010_validate_audit",
            }
            assert {r[1] for r in after[2] if r[1].startswith("rh020_")} == {
                "rh020_resource_version", "rh020_validate_resource_audit",
                "rh020_mentor_session_version", "rh020_validate_mentor_audit",
            }
            assert {r[1] for r in after[2] if r[1].startswith("rh023_")} == {"rh023_validate_audit"}
            assert [r[:2] for r in after[0] if r[0] != "v_audit_events"] == [r[:2] for r in before[0]]
            assert [(r[0], r[1]) for r in after[0] if r[0] == "v_audit_events"] == [("v_audit_events", "v")]
            assert sorted(p[0] for p in after[1]) == sorted([
                *(p[0] for p in before[1]), "fn_mask_phone",
                "fn_calculate_team_compatibility", "fn_recommend_team_members",
                "sp_create_research_resource", "sp_edit_research_resource",
                "sp_schedule_mentor_session", "sp_reschedule_mentor_session",
                "sp_complete_mentor_session", "sp_cancel_mentor_session", "fn_completed_mentor_feedback",
                "fn_admin_accounts", "sp_admin_set_role", "sp_admin_set_account_status", "sp_change_own_password",
            ])
        validated = run_seed(engine, settings, settings.postgres_db, dataset, validate_only=True)
        assert validated["outcome"] == "validated" and validated["alembic_revision"] == HEAD
        assert validated["fingerprint"] == seeded["fingerprint"]
        assert validated["observed_counts"] == seeded["observed_counts"]
        assert validated["validation"] == {**seeded["validation"], "ck_recommendation_profiles_consent_state": 0}

        with engine.connect() as db:
            migrate(db, BASELINE, downgrade=True)
            assert revision(db) == BASELINE
            assert public_inventory(db) == before
            assert db.exec_driver_sql("""
                SELECT count(*) FROM pg_roles
                WHERE rolname IN ('rh_owner', 'rh_app', 'rh_authz', 'rh_command',
                                  'rh_report', 'rh_mask', 'rh_observer')
            """).scalar_one() == 7
            assert db.exec_driver_sql("SELECT to_regnamespace('rh_private')").scalar_one() is None
        with engine.connect() as db:
            migrate(db)
            assert revision(db) == HEAD
            assert public_inventory(db) == after
        print(f"MIGRATION {BASELINE} -> {HEAD} -> {BASELINE} -> {HEAD} "
              f"rows={sum(seeded['observed_counts'].values())} fingerprint_preserved=True")


def test_fresh_head_catalog_separates_ownership_and_revokes_public(disposable_postgres):
    with disposable_postgres("rh009_catalog_") as engine:
        with engine.connect() as db:
            migrate(db)
            assert revision(db) == HEAD
        with engine.begin() as db:
            roles = db.exec_driver_sql("""
                SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls
                FROM pg_roles WHERE rolname IN (
                    'rh_owner', 'rh_command', 'rh_app', 'rh_observer', 'rh_mask', 'rh_authz', 'rh_report'
                ) ORDER BY rolname
            """).all()
            assert len(roles) == 7 and not any(any(row[1:]) for row in roles)
            assert db.exec_driver_sql("""
                SELECT count(*) FROM pg_auth_members WHERE roleid IN (
                    'rh_owner'::regrole, 'rh_authz'::regrole, 'rh_command'::regrole,
                    'rh_report'::regrole, 'rh_mask'::regrole
                )
            """).scalar_one() == 0
            assert db.exec_driver_sql("""
                SELECT p.proowner::regrole::text, p.prosecdef, count(*)
                FROM pg_proc p WHERE p.pronamespace = 'public'::regnamespace AND p.prokind = 'p'
                GROUP BY 1, 2 ORDER BY 1
            """).all() == [("rh_command", True, 13), ("rh_credential_owner", True, 1)]
            assert db.exec_driver_sql("""
                SELECT c.relowner::regrole::text, c.relrowsecurity, c.relforcerowsecurity, count(*)
                FROM pg_class c WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
                  AND c.relname <> 'alembic_version' GROUP BY 1, 2, 3
            """).all() == [("rh_owner", True, True, 20)]
            assert db.exec_driver_sql("""
                SELECT p.proname FROM pg_proc p
                CROSS JOIN LATERAL aclexplode(COALESCE(p.proacl, acldefault('f', p.proowner))) a
                WHERE p.pronamespace IN ('public'::regnamespace, 'rh_private'::regnamespace)
                    AND a.grantee = 0 AND a.privilege_type = 'EXECUTE'
            """).all() == []
            assert db.exec_driver_sql("""
                SELECT relowner::regrole::text, count(*) FROM pg_class
                WHERE relnamespace = 'public'::regnamespace AND relkind = 'v'
                GROUP BY 1 ORDER BY 1
            """).all() == [("rh_mask", 1), ("rh_report", 8)]
            assert db.exec_driver_sql("""
                SELECT count(*) FROM pg_policies WHERE schemaname = 'public' AND 'public' = ANY (roles)
            """).scalar_one() == 0
            db.exec_driver_sql("INSERT INTO public.roles (code) VALUES ('test_owner_visibility')")
            db.exec_driver_sql("SET LOCAL ROLE rh_owner")
            assert db.exec_driver_sql("SELECT id FROM public.roles").all() == []


def test_upgrade_rejects_unrelated_objects_without_reassigning_them(disposable_postgres):
    with disposable_postgres("rh009_unrelated_") as engine:
        with engine.connect() as db:
            migrate(db, BASELINE)
        with engine.begin() as db:
            db.exec_driver_sql("CREATE TABLE public.unrelated_evidence (id bigint)")
        with engine.connect() as db, pytest.raises(DBAPIError, match="Review unexpected public objects"):
            migrate(db)
        with engine.connect() as db:
            assert revision(db) == BASELINE
            assert db.exec_driver_sql("""
                SELECT c.relowner = current_user::regrole
                FROM pg_class c WHERE c.oid = 'public.unrelated_evidence'::regclass
            """).scalar_one()

        with engine.begin() as db:
            db.exec_driver_sql("DROP TABLE public.unrelated_evidence")
            db.exec_driver_sql("ALTER DEFAULT PRIVILEGES FOR ROLE rh_owner REVOKE EXECUTE ON ROUTINES FROM PUBLIC")
        with engine.connect() as db, pytest.raises(DBAPIError, match="Review nonstandard default ACLs"):
            migrate(db)
        with engine.connect() as db:
            assert revision(db) == BASELINE
            assert db.exec_driver_sql("""
                SELECT count(*) FROM pg_default_acl WHERE defaclrole = 'rh_owner'::regrole
            """).scalar_one() == 1


def test_provisioning_rejects_existing_members_of_privileged_roles(disposable_postgres):
    role_script = (ROOT / "database" / "provision_roles.sql").read_text(encoding="utf-8")
    validation = role_script.split("BEGIN;", 1)[1].rsplit("COMMIT;", 1)[0]
    with disposable_postgres("rh009_provision_") as engine:
        with engine.connect() as db:
            # The privileged membership and validation are always rolled back.
            with db.begin() as transaction:
                member = engine.url.database
                db.exec_driver_sql(f'CREATE ROLE "{member}" NOLOGIN')
                db.exec_driver_sql(f'GRANT rh_command TO "{member}"')
                with pytest.raises(DBAPIError, match="Unexpected role attributes or membership"), db.begin_nested():
                    db.exec_driver_sql(validation)
                transaction.rollback()
