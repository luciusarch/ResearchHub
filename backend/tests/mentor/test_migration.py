from alembic import command
from alembic.config import Config

from app.benchmark.dataset import ALEMBIC
from authorization.conftest import actor, migrate
from integrity.fixtures import add_user, execute, expect_error
from masking_audit.audit_fixtures import committed_events
from masking_audit.conftest import privacy_database  # noqa: F401
from recommendations.conftest import actor as runtime_actor
from .test_commands import FUTURE, SCHEDULE

PREVIOUS = "0027_library_resource_commands"
HEAD = "0028_mentor_session_commands"
AUDIT = "SELECT * FROM public.audit_logs ORDER BY id"
CONSENT = "SELECT * FROM rh_private.recommendation_consent_events ORDER BY id"
DISPATCH = ("SELECT pg_get_triggerdef(oid) FROM pg_trigger "
            "WHERE tgrelid = 'public.audit_logs'::regclass AND tgname = 'rh010_validate_audit'")


def revision(db):
    return db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one()


def test_0027_round_trip_preserves_business_library_consent_and_session_history(privacy_database):
    engine, manifest = privacy_database
    with engine.connect() as db:
        migrate(db, PREVIOUS)
    assert len(committed_events(engine, manifest)) == 5
    with engine.begin() as db:
        student = add_user(db, "mentor-migration-consent@example.invalid")
        execute(db, """
            INSERT INTO public.user_roles (user_id, role_id)
            SELECT :student, id FROM public.roles WHERE code = 'student'
        """, student=student)
        project, leader = db.exec_driver_sql("""
            SELECT p.id, m.user_id FROM public.projects p
            JOIN public.project_members m ON m.project_id = p.id
            JOIN public.users u ON u.id = m.user_id
            WHERE p.status = 'active' AND m.member_role = 'leader' AND m.ended_at IS NULL AND u.is_active
            ORDER BY p.id LIMIT 1
        """).one()
        actor(db, student)
        assert db.exec_driver_sql("SELECT rh_team.grant_recommendation_consent(1)").scalar_one()
        assert db.exec_driver_sql("SELECT rh_team.withdraw_recommendation_consent()").scalar_one()
        actor(db, leader)
        resource = execute(db, """
            CALL public.sp_create_research_resource(:project, 'Fixture', '10.1234/l2-fixture', NULL, NULL, NULL, NULL)
        """, project=project).one()
        execute(db, """
            CALL public.sp_edit_research_resource(:project, :id, 1, 'Edited fixture', NULL, NULL, NULL)
        """, project=project, id=resource.resource_id)
        db.exec_driver_sql("RESET ROLE")

        old_audit = db.exec_driver_sql(AUDIT).all()
        old_consent = db.exec_driver_sql(CONSENT).all()
        old_sessions = db.exec_driver_sql("SELECT to_jsonb(s) FROM public.mentor_sessions s ORDER BY id").scalars().all()
        old_dispatch = db.exec_driver_sql(DISPATCH).scalar_one()
        assert len(old_audit) == 7 and len(old_consent) == 2 and old_sessions
    with engine.connect() as db:
        for target, downgrade in ((HEAD, False), (PREVIOUS, True), (HEAD, False)):
            migrate(db, target, downgrade=downgrade)
            assert revision(db) == target
            assert db.exec_driver_sql(AUDIT).all() == old_audit
            assert db.exec_driver_sql(CONSENT).all() == old_consent
            assert db.exec_driver_sql("""
                SELECT to_jsonb(s) - 'session_version' - 'changed_at' FROM public.mentor_sessions s ORDER BY id
            """).scalars().all() == old_sessions
            if downgrade:
                assert db.exec_driver_sql(DISPATCH).scalar_one() == old_dispatch
                assert db.exec_driver_sql(
                    "SELECT to_regprocedure('public.fn_completed_mentor_feedback(bigint)')"
                ).scalar_one() is None
            else:
                assert db.exec_driver_sql("""
                    SELECT DISTINCT session_version, changed_at FROM public.mentor_sessions
                """).all() == [(1, None)]
            db.rollback()
        migrate(db, "head")
        config = Config(str(ALEMBIC))
        config.attributes["connection"] = db
        command.check(config)
    print(f"RH020_L2_MIGRATION previous={PREVIOUS} head={HEAD} round_trip=ok sessions={len(old_sessions)} "
          "business_audit=5 resource_audit=2 consent=2 latest_head_drift=0")


def test_downgrade_fails_closed_when_mentor_audit_exists(mentor):
    with mentor.app.begin() as db:
        runtime_actor(db, mentor.advisor)
        execute(db, SCHEDULE, project=mentor.project, time=FUTURE).one()
    with mentor.owner.connect() as db:
        installed_head = revision(db)
        previous = db.exec_driver_sql(AUDIT).all()
        db.rollback()
        with expect_error("P0001"):
            migrate(db, PREVIOUS, downgrade=True)
        assert revision(db) == installed_head
        assert db.exec_driver_sql(AUDIT).all() == previous
        assert db.exec_driver_sql("""
            SELECT count(*) FROM pg_trigger
            WHERE tgrelid = 'public.audit_logs'::regclass AND tgname = 'rh020_validate_mentor_audit'
        """).scalar_one() == 1
    print("RH020_L2_MIGRATION downgrade_with_mentor_history=blocked history=preserved")
