from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic

import pytest
import sqlalchemy as sa

from app.auth.runtime import RuntimeIdentityError, check_identity
from app.benchmark.dataset import migrate
from .conftest import BASE, CONSENT, actor


def state(db, user):
    return db.execute(sa.text("""
        SELECT availability_hours, interest_category, experience_count,
               consent_granted_at, consent_withdrawn_at, consent_version
        FROM public.recommendation_profiles WHERE user_id = :user
    """), {"user": user}).one()


def events(db, user):
    return db.execute(sa.text("""
        SELECT event_kind, consent_version, occurred_at FROM rh_private.recommendation_consent_events
        WHERE user_id = :user ORDER BY id
    """), {"user": user}).all()


def change(db, user, statement):
    with db.app.begin() as connection:
        actor(connection, user)
        return connection.exec_driver_sql(statement).scalar()


def rejects(connection, statement, sqlstate="42501"):
    with pytest.raises(sa.exc.DBAPIError) as error, connection.begin_nested():
        connection.exec_driver_sql(statement)
    assert error.value.orig.sqlstate == sqlstate


def eligible(db, user):
    with db.owner.begin() as connection:
        connection.exec_driver_sql("SET LOCAL ROLE rh_recommend")
        actor(connection, user)
        return connection.execute(sa.text(
            "SELECT user_id FROM rh_private.eligible_recommendation_ids(:project, NULL) ORDER BY user_id"
        ), {"project": db.people.project}).scalars().all()


def test_historical_profile_requires_explicit_grant_and_regrant(recommendation_db):
    db = recommendation_db
    user, leader = db.people.candidate, db.people.leader
    with db.owner.connect() as connection:
        assert state(connection, user) == (8, "Computing", 3, None, None, None)
    assert eligible(db, leader) == []
    change(db, user, "SELECT rh_team.update_recommendation_preferences(6, 'Computing', 4)")
    assert eligible(db, leader) == []
    grant = "SELECT rh_team.grant_recommendation_consent(1)"
    withdraw = "SELECT rh_team.withdraw_recommendation_consent()"
    assert change(db, user, grant) is True
    assert change(db, user, grant) is False
    assert eligible(db, leader) == [user]
    assert eligible(db, db.people.outsider) == []
    assert eligible(db, db.people.admin) == []
    assert change(db, user, withdraw) is True
    assert change(db, user, withdraw) is False
    assert eligible(db, leader) == []
    change(db, user, "SELECT rh_team.update_recommendation_preferences(NULL, NULL, NULL)")
    assert eligible(db, leader) == []
    assert change(db, user, grant) is True
    assert eligible(db, leader) == [user]
    with db.owner.connect() as connection:
        logged = events(connection, user)
        assert [(kind, version) for kind, version, _ in logged] == [("granted", 1), ("withdrawn", 1), ("granted", 1)]
        assert logged[0][2] <= logged[1][2] <= logged[2][2]
        assert tuple(state(connection, user)) == (None, None, None, logged[2][2], None, 1)
    print("RH019_CONSENT historical=opted_out edit=unchanged explicit=visible withdrawal=hidden regrant=visible events=3")


def test_consent_version_and_invalid_profile_states(recommendation_db):
    db = recommendation_db
    with db.app.begin() as connection:
        actor(connection, db.people.candidate)
        for version in ("NULL", "0", "2"):
            rejects(connection, f"SELECT rh_team.grant_recommendation_consent({version})", "22023")
        rejects(connection, "SELECT rh_team.update_recommendation_preferences(-1, NULL, NULL)", "23514")
    with db.owner.begin() as connection:
        row = f"WHERE user_id = {db.people.candidate}"
        for assignment in (
            "consent_version = 1",
            "consent_granted_at = clock_timestamp()",
            "consent_granted_at = 'infinity', consent_version = 1",
            "consent_granted_at = clock_timestamp(), consent_version = 0",
            "consent_granted_at = clock_timestamp(), consent_withdrawn_at = '-infinity', consent_version = 1",
            "consent_granted_at = '2026-01-02T00:00:00Z', consent_withdrawn_at = '2026-01-01T00:00:00Z', consent_version = 1",
        ):
            rejects(connection, f"UPDATE public.recommendation_profiles SET {assignment} {row}", "23514")
        connection.exec_driver_sql(f"""
            UPDATE public.recommendation_profiles SET
              consent_granted_at = '2026-01-01T00:00:00Z', consent_version = 2 {row}
        """)
    assert eligible(db, db.people.leader) == []
    assert change(db, db.people.candidate, "SELECT rh_team.grant_recommendation_consent(1)") is True
    assert eligible(db, db.people.leader) == [db.people.candidate]
    print("RH019_CONSENT invalid_version=22023 invalid_state=23514 noncurrent_version=excluded")


def test_restricted_login_and_actor_ownership(recommendation_db):
    db = recommendation_db
    with db.app.begin() as connection:
        check_identity(connection, "rh_app")
        for user in (None, db.people.inactive, db.people.admin, db.people.advisor):
            actor(connection, user)
            for statement in (
                "SELECT rh_team.grant_recommendation_consent(1)",
                "SELECT rh_team.withdraw_recommendation_consent()",
                "SELECT rh_team.update_recommendation_preferences(1, NULL, NULL)",
            ):
                rejects(connection, statement)
        actor(connection, db.people.other)
        rejects(connection, "SELECT rh_team.grant_recommendation_consent(100, 1)", "42883")
        rejects(connection, "SELECT rh_team.withdraw_recommendation_consent(100)", "42883")
        for statement in (
            "SELECT availability_hours FROM public.recommendation_profiles",
            f"UPDATE public.recommendation_profiles SET consent_version=1 WHERE user_id={db.people.candidate}",
            "SELECT email FROM public.users",
            "SELECT phone FROM public.users",
            "SELECT password_hash FROM public.users",
            "SELECT * FROM rh_private.recommendation_consent_events",
            "SELECT * FROM rh_private.eligible_recommendation_ids(1,NULL)",
            "SET ROLE rh_recommend",
        ):
            rejects(connection, statement)
    assert change(db, db.people.candidate, "SELECT rh_team.grant_recommendation_consent(1)") is True
    assert change(db, db.people.other, "SELECT rh_team.withdraw_recommendation_consent()") is False
    assert eligible(db, db.people.leader) == [db.people.candidate]
    with db.reader.begin() as connection:
        check_identity(connection, "rh_credential_reader")
        rejects(connection, "SELECT rh_team.grant_recommendation_consent(1)")
        rejects(connection, "SELECT * FROM public.recommendation_profiles")
    with db.owner.begin() as connection:
        connection.exec_driver_sql("SET LOCAL ROLE rh_observer")
        rejects(connection, "SELECT rh_team.grant_recommendation_consent(1)")
    print("RH019_AUTHZ actual_logins=2 own_only=true private_fields=42501 credential_reader=42501 observer=42501")


def test_runtime_rejects_granted_profile_privilege(recommendation_db):
    db = recommendation_db
    with db.owner.begin() as connection:
        connection.exec_driver_sql("GRANT SELECT (availability_hours) ON public.recommendation_profiles TO rh_app")
    with db.app.connect() as connection, pytest.raises(RuntimeIdentityError, match="recommendation"):
        check_identity(connection, "rh_app")


def test_local_actor_boundary_and_append_only_atomic_history(recommendation_db):
    db = recommendation_db
    user = db.people.candidate
    grant = "SELECT rh_team.grant_recommendation_consent(1)"
    with db.app.connect() as connection:
        with connection.begin() as transaction:
            actor(connection, user)
            assert connection.exec_driver_sql(grant).scalar_one() is True
            transaction.rollback()
        with connection.begin():
            rejects(connection, grant)
    with db.owner.connect() as connection:
        assert state(connection, user)[3:] == (None, None, None)
        assert events(connection, user) == []
    assert change(db, user, grant)
    with db.app.connect() as connection:
        with connection.begin() as transaction:
            actor(connection, user)
            assert connection.exec_driver_sql("SELECT rh_team.withdraw_recommendation_consent()").scalar_one() is True
            transaction.rollback()
    with db.owner.begin() as connection:
        logged = events(connection, user)
        assert len(logged) == 1 and logged[0][0] == "granted"
        assert state(connection, user)[4] is None
        for operation in (
            "UPDATE rh_private.recommendation_consent_events SET event_kind='withdrawn'",
            "DELETE FROM rh_private.recommendation_consent_events",
            "TRUNCATE rh_private.recommendation_consent_events",
        ):
            rejects(connection, operation)
    print("RH019_CONSENT grant_rollback=atomic withdrawal_rollback=atomic append_only=true actor_transaction_local=true")


def test_consistent_concurrent_withdrawal_then_regrant(recommendation_db):
    db = recommendation_db
    user = db.people.candidate
    grant = "SELECT rh_team.grant_recommendation_consent(1)"
    assert change(db, user, grant)
    writer_ready = Event()
    writer_pid = []

    def regrant():
        with db.app.begin() as connection:
            actor(connection, user)
            writer_pid.append(connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one())
            writer_ready.set()
            return connection.exec_driver_sql(grant).scalar_one()

    with ThreadPoolExecutor(max_workers=1) as workers:
        with db.app.begin() as withdrawal, db.owner.connect() as observer:
            actor(withdrawal, user)
            hold = withdrawal.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            assert withdrawal.exec_driver_sql("SELECT rh_team.withdraw_recommendation_consent()").scalar_one()
            pending = workers.submit(regrant)
            assert writer_ready.wait(3)
            deadline = monotonic() + 3
            while monotonic() < deadline:
                blockers = observer.execute(sa.text("SELECT pg_blocking_pids(:pid)"), {"pid": writer_pid[0]}).scalar_one()
                if hold in blockers:
                    break
                Event().wait(0.01)
            assert hold in blockers and not pending.done()
        assert pending.result(timeout=5) is True
    with db.owner.connect() as connection:
        assert [row.event_kind for row in events(connection, user)] == ["granted", "withdrawn", "granted"]
    assert eligible(db, db.people.leader) == [user]
    print("RH019_CONSENT simultaneous=blocked_then_serialized distinct_backends=true final=regranted")


def test_existing_business_audit_is_unchanged(recommendation_db):
    db = recommendation_db
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        new_project = connection.exec_driver_sql("""
            CALL public.sp_create_project('Synthetic audit', 'Synthetic record', statement_timestamp(), NULL, NULL, 3, NULL)
        """).scalar_one()
        assert connection.exec_driver_sql("SELECT rh_team.grant_recommendation_consent(1)").scalar_one()
    with db.owner.connect() as connection:
        audit = connection.exec_driver_sql("SELECT action, entity_id, new_data FROM public.audit_logs").one()
        assert audit == ("project_created", new_project, {"status": "planning", "opportunity_id": None})
        assert [row.event_kind for row in events(connection, db.people.leader)] == ["granted"]
    print("RH019_CONSENT existing_audit=project_created unchanged_payload=true history_separate=true")


def test_empty_downgrade_reup_and_guard_preserves_nonempty_history(recommendation_db):
    db = recommendation_db
    with db.owner.connect() as connection:
        migrate(connection, BASE, downgrade=True)
        assert connection.exec_driver_sql("SELECT to_regnamespace('rh_team')").scalar_one() is None
        connection.rollback()
        migrate(connection, CONSENT)
        assert connection.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == CONSENT
        assert state(connection, db.people.candidate)[3:] == (None, None, None)
    with db.app.begin() as connection:
        actor(connection, db.people.candidate)
        assert connection.exec_driver_sql("SELECT rh_team.grant_recommendation_consent(1)").scalar_one()
        assert connection.exec_driver_sql("SELECT rh_team.withdraw_recommendation_consent()").scalar_one()
    with db.owner.connect() as connection, pytest.raises(sa.exc.DBAPIError) as error:
        migrate(connection, BASE, downgrade=True)
    assert error.value.orig.diag.constraint_name == "rh019_consent_history_retained"
    with db.owner.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == CONSENT
        assert [row.event_kind for row in events(connection, db.people.candidate)] == ["granted", "withdrawn"]
    print("RH019_MIGRATION empty=0022-0023-0022-0023 populated_downgrade=23514 history_preserved=true")
