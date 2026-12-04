from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from queue import Queue

import pytest

from integrity.fixtures import execute, expect_error, reject
from integrity.test_concurrency import bounded_writer, observe_blocker
from recommendations.conftest import actor

SCHEDULE = "CALL public.sp_schedule_mentor_session(:project, :time, NULL, NULL)"
RESCHEDULE = "CALL public.sp_reschedule_mentor_session(:project, :session, :version, :time, NULL)"
COMPLETE = "CALL public.sp_complete_mentor_session(:project, :session, :version, :feedback, NULL)"
CANCEL = "CALL public.sp_cancel_mentor_session(:project, :session, :version, NULL)"
FEEDBACK = "SELECT * FROM public.fn_completed_mentor_feedback(:project)"
AUDIT = "SELECT actor_id, action, entity_type, entity_id, occurred_at, old_data, new_data FROM public.audit_logs ORDER BY id"
SESSIONS = """
    SELECT id, project_id, advisor_id, scheduled_at, status, feedback, session_version, changed_at
    FROM public.mentor_sessions ORDER BY id
"""
END_ASSIGNMENT = """
    UPDATE public.project_advisors SET ended_at = clock_timestamp()
    WHERE project_id = :project AND advisor_id = :advisor
"""
FUTURE = datetime.fromisoformat("2090-01-01T12:00:00+03:00")
LATER = datetime.fromisoformat("2090-02-01T08:00:00-05:00")
PRIVATE_FEEDBACK = "Synthetic feedback for the project."


def schedule(mentor, *, session_time=FUTURE):
    with mentor.app.begin() as db:
        assert db.exec_driver_sql("SELECT session_user, current_user").one() == ("rh_app", "rh_app")
        actor(db, mentor.advisor)
        row = execute(db, SCHEDULE, project=mentor.project, time=session_time).one()
        assert row.session_version == 1
        return row.session_id


def edit(db, mentor, statement, session, **fields):
    return execute(db, statement, project=mentor.project, session=session, version=1, **fields).scalar_one()


def test_schedule_uses_actor_and_writes_exact_audit(mentor):
    session = schedule(mentor)
    with mentor.owner.connect() as db:
        row = db.exec_driver_sql(SESSIONS).one()
        assert row[:7] == (
            session, mentor.project, mentor.advisor, FUTURE.astimezone(timezone.utc), "scheduled", None, 1,
        )
        assert db.exec_driver_sql(AUDIT).one() == (
            mentor.advisor, "mentor_session_scheduled", "mentor_session", session, row.changed_at, None,
            {"project_id": mentor.project, "status": "scheduled", "session_version": 1},
        )


def test_reschedule_preserves_identity_and_normalizes_timestamp(mentor):
    session = schedule(mentor)
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        assert edit(db, mentor, RESCHEDULE, session, time=LATER) == 2
    with mentor.owner.connect() as db:
        row = db.exec_driver_sql(SESSIONS).one()
        assert row[:7] == (session, mentor.project, mentor.advisor, LATER.astimezone(timezone.utc),
                           "scheduled", None, 2)
        assert db.exec_driver_sql(AUDIT).all()[-1][1:] == (
            "mentor_session_rescheduled", "mentor_session", session, row.changed_at, None,
            {"project_id": mentor.project, "status": "scheduled", "session_version": 2},
        )


@pytest.mark.parametrize("feedback", [None, PRIVATE_FEEDBACK, "ş" * 4000], ids=["null", "text", "at-bound"])
def test_completion_keeps_schedule_and_audits_metadata_without_feedback(mentor, feedback):
    session = schedule(mentor)
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        assert edit(db, mentor, COMPLETE, session, feedback=feedback) == 2
    with mentor.owner.connect() as db:
        row = db.exec_driver_sql(SESSIONS).one()
        assert row[:7] == (session, mentor.project, mentor.advisor, FUTURE, "completed", feedback, 2)
        assert db.exec_driver_sql(AUDIT).all()[-1][1:] == (
            "mentor_session_completed", "mentor_session", session, row.changed_at, None,
            {"project_id": mentor.project, "status": "completed", "session_version": 2},
        )


def test_cancellation_preserves_schedule_and_assignment_history(mentor):
    session = schedule(mentor)
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        assert edit(db, mentor, CANCEL, session) == 2
    with mentor.owner.begin() as db:
        execute(db, END_ASSIGNMENT, project=mentor.project, advisor=mentor.advisor)
    with mentor.owner.connect() as db:
        row = db.exec_driver_sql(SESSIONS).one()
        assert row[:7] == (session, mentor.project, mentor.advisor, FUTURE, "cancelled", None, 2)
        assert db.exec_driver_sql(AUDIT).all()[-1][1:] == (
            "mentor_session_cancelled", "mentor_session", session, row.changed_at, None,
            {"project_id": mentor.project, "status": "cancelled", "session_version": 2},
        )


def test_terminal_sessions_do_not_reopen_or_accept_product_edits(mentor):
    completed, cancelled = schedule(mentor), schedule(mentor)
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        edit(db, mentor, COMPLETE, completed, feedback=None)
        edit(db, mentor, CANCEL, cancelled)
        for session in (completed, cancelled):
            for statement, extra in ((RESCHEDULE, {"time": LATER}), (COMPLETE, {"feedback": None}), (CANCEL, {})):
                reject(db, "P2001", "ri_mentor_sessions_transition", statement,
                       project=mentor.project, session=session, version=2, **extra)
    with mentor.owner.begin() as db:
        reject(db, "P2001", "ri_mentor_sessions_transition",
               "UPDATE public.mentor_sessions SET status = 'scheduled'")
        reject(db, "P2001", "ri_mentor_sessions_transition", """
            INSERT INTO public.mentor_sessions (project_id, advisor_id, scheduled_at, status)
            VALUES (:project, :advisor, :time, 'completed')
        """, project=mentor.project, advisor=mentor.advisor, time=FUTURE)
        assert len(db.exec_driver_sql(AUDIT).all()) == 4


def test_actor_scope_denies_unassigned_inactive_wrong_project_or_other_advisor(mentor):
    session = schedule(mentor)
    for identity, project in (
        (None, mentor.project), (mentor.unassigned, mentor.project), (mentor.former, mentor.project),
        (mentor.inactive, mentor.project), (mentor.advisor, mentor.other_project),
        (mentor.other_advisor, mentor.other_project), (mentor.other_advisor, mentor.project),
    ):
        with mentor.app.begin() as db:
            actor(db, identity)
            if identity != mentor.other_advisor:
                reject(db, "42501", None, SCHEDULE, project=project, time=FUTURE)
            for statement, extra in ((RESCHEDULE, {"time": LATER}), (COMPLETE, {"feedback": None}), (CANCEL, {})):
                reject(db, "42501", None, statement, project=project, session=session, version=1, **extra)
    with mentor.owner.connect() as db:
        assert len(db.exec_driver_sql(AUDIT).all()) == 1


def test_assignment_alone_does_not_authorize_student_admin_or_coordinator(mentor):
    for identity in (mentor.member, mentor.admin, mentor.coordinator):
        with mentor.app.begin() as db:
            actor(db, identity)
            reject(db, "42501", None, SCHEDULE, project=mentor.project, time=FUTURE)


def test_nonfinite_timestamps_invalid_versions_and_oversize_feedback_are_rejected(mentor):
    session = schedule(mentor)
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        for value in (None, "infinity", "-infinity"):
            reject(db, "22023", None, SCHEDULE, project=mentor.project, time=value)
            reject(db, "22023", None, RESCHEDULE, project=mentor.project, session=session, version=1, time=value)
        for version in (None, 0, -1):
            reject(db, "22023", None, CANCEL, project=mentor.project, session=session, version=version)
        reject(db, "22023", None, COMPLETE, project=mentor.project, session=session, version=1, feedback="ş" * 4001)
    with mentor.owner.connect() as db:
        assert db.exec_driver_sql(SESSIONS).one().session_version == 1
        assert len(db.exec_driver_sql(AUDIT).all()) == 1


def overlap(mentor, first_engine, second_engine, first, second, sqlstate, constraint):
    second_pid = Queue(maxsize=1)

    def contend():
        with expect_error(sqlstate, constraint), second_engine.begin() as db:
            second_pid.put(bounded_writer(db))
            second(db)

    with ThreadPoolExecutor(max_workers=1) as executor:
        with mentor.owner.connect() as observer, first_engine.begin() as db:
            first_pid = bounded_writer(db)
            first(db)
            contender = executor.submit(contend)
            blocked = second_pid.get(timeout=5)
            assert blocked != first_pid
            assert first_pid in observe_blocker(observer, first_pid, blocked, contender)
        contender.result(timeout=10)


def test_concurrent_reschedule_accepts_one_expected_version(mentor):
    session = schedule(mentor)

    def reschedule(db, new_time):
        actor(db, mentor.advisor)
        assert edit(db, mentor, RESCHEDULE, session, time=new_time) == 2

    overlap(mentor, mentor.app, mentor.app, lambda db: reschedule(db, LATER), lambda db: reschedule(db, FUTURE),
            "P2001", "rh020_stale_mentor_session")
    with mentor.owner.connect() as db:
        assert db.exec_driver_sql(SESSIONS).one()[3:7] == (LATER, "scheduled", None, 2)
        assert [event.new_data["session_version"] for event in db.exec_driver_sql(AUDIT)] == [1, 2]
    print("RH020_L2_RACE reschedule overlap=pg_blocking_pids committed=1 stale=P2001 version=2 audit_delta=1")


@pytest.mark.parametrize("first", ["end", "schedule"])
def test_assignment_end_and_schedule_serialize_without_unresolved_session(mentor, first):
    def start(db):
        actor(db, mentor.advisor)
        execute(db, SCHEDULE, project=mentor.project, time=FUTURE).one()

    def end(db):
        execute(db, END_ASSIGNMENT, project=mentor.project, advisor=mentor.advisor)

    if first == "end":
        overlap(mentor, mentor.owner, mentor.app, end, start, "42501", None)
    else:
        overlap(mentor, mentor.app, mentor.owner, start, end, "P2001", "ri_mentor_sessions_active_advisor")
    with mentor.owner.connect() as db:
        ended_at = execute(db, """
            SELECT ended_at FROM public.project_advisors WHERE project_id = :project AND advisor_id = :advisor
        """, project=mentor.project, advisor=mentor.advisor).scalar_one()
        assert (ended_at is not None) == (first == "end")
        assert len(db.exec_driver_sql(SESSIONS).all()) == len(db.exec_driver_sql(AUDIT).all()) == int(first == "schedule")
    print(f"RH020_L2_RACE assignment first={first} overlap=pg_blocking_pids unresolved=0")


@pytest.mark.parametrize("revoke", ["account", "role"])
def test_command_rechecks_account_and_role_after_project_lock_wait(mentor, revoke):
    def revoke_while_locked(db):
        execute(db, "SELECT id FROM public.projects WHERE id = :project FOR NO KEY UPDATE", project=mentor.project)
        statement = ("UPDATE public.users SET is_active = false WHERE id = :advisor" if revoke == "account"
                     else "DELETE FROM public.user_roles WHERE user_id = :advisor")
        execute(db, statement, advisor=mentor.advisor)

    def start(db):
        actor(db, mentor.advisor)
        execute(db, SCHEDULE, project=mentor.project, time=FUTURE)

    overlap(mentor, mentor.owner, mentor.app, revoke_while_locked, start, "42501", None)
    with mentor.owner.connect() as db:
        assert db.exec_driver_sql(SESSIONS).all() == db.exec_driver_sql(AUDIT).all() == []
    print(f"RH020_L2_RACE revoked={revoke} overlap=pg_blocking_pids rejected=42501")


def test_canonical_workload_tracks_only_future_scheduled_sessions(mentor):
    past = schedule(mentor, session_time=datetime(2025, 1, 1, tzinfo=timezone.utc))
    future = schedule(mentor)
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        workload = "SELECT upcoming_session_count FROM public.v_mentor_workload WHERE advisor_id = :advisor"

        def upcoming():
            return execute(db, workload, advisor=mentor.advisor).scalar_one()

        assert upcoming() == 1
        assert edit(db, mentor, RESCHEDULE, past, time=FUTURE) == 2
        assert upcoming() == 2
        assert edit(db, mentor, COMPLETE, future, feedback=None) == 2
        assert upcoming() == 1
        assert execute(db, CANCEL, project=mentor.project, session=past, version=2).scalar_one() == 3
        assert upcoming() == 0
    print("RH020_L2_WORKLOAD upcoming=1,2,1,0 source=v_mentor_workload")


def test_completed_projection_keeps_drafts_and_cancelled_feedback_private(mentor):
    complete, scheduled, cancelled = schedule(mentor), schedule(mentor), schedule(mentor)
    with mentor.owner.begin() as db:
        # The legacy schema allowed feedback in non-completed rows. Preserve it, but never project it.
        execute(db, """
            UPDATE public.mentor_sessions SET feedback = 'Legacy hidden feedback' WHERE id IN (:scheduled, :cancelled)
        """, scheduled=scheduled, cancelled=cancelled)
        execute(db, "UPDATE public.mentor_sessions SET status = 'cancelled' WHERE id = :session", session=cancelled)
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        assert edit(db, mentor, COMPLETE, complete, feedback=PRIVATE_FEEDBACK) == 2
    for identity in (mentor.leader, mentor.member, mentor.advisor, mentor.other_advisor, mentor.coordinator):
        with mentor.app.begin() as db:
            actor(db, identity)
            assert execute(db, FEEDBACK, project=mentor.project).all() == [(complete, FUTURE, PRIVATE_FEEDBACK)]
            own = db.exec_driver_sql("""
                SELECT id, status, feedback, session_version FROM public.mentor_sessions ORDER BY id
            """).all()
            if identity == mentor.advisor:
                assert own == [(complete, "completed", PRIVATE_FEEDBACK, 2),
                               (scheduled, "scheduled", "Legacy hidden feedback", 2),
                               (cancelled, "cancelled", "Legacy hidden feedback", 3)]
            else:
                assert own == []
    print("RH020_L2_PROJECTION completed=1 scheduled=0 cancelled=0 own_read=unchanged")


def test_project_projection_rejects_cross_project_and_unauthorized_actors(mentor):
    for identity, project in (
        (None, mentor.project), (mentor.outsider, mentor.project), (mentor.admin, mentor.project),
        (mentor.inactive, mentor.project), (mentor.former, mentor.project), (mentor.unassigned, mentor.project),
        (mentor.advisor, mentor.other_project), (mentor.coordinator, mentor.other_project),
        (mentor.leader, 9_000_000), (mentor.leader, None),
    ):
        with mentor.app.begin() as db:
            actor(db, identity)
            reject(db, "42501", None, FEEDBACK, project=project)
    with mentor.app.begin() as db:
        actor(db, mentor.leader)
        assert execute(db, FEEDBACK, project=mentor.other_project).all() == []


def test_mentor_audit_rolls_back_with_command_and_rejects_invalid_envelopes(mentor):
    session = schedule(mentor)
    with mentor.app.connect() as db:
        actor(db, mentor.advisor)
        edit(db, mentor, COMPLETE, session, feedback=PRIVATE_FEEDBACK)
        execute(db, SCHEDULE, project=mentor.project, time=FUTURE)
        db.rollback()
    with mentor.owner.begin() as db:
        db.exec_driver_sql("""
            CREATE FUNCTION public.fixture_tamper_mentor_audit() RETURNS trigger LANGUAGE plpgsql AS $fixture$
            BEGIN
                CASE current_setting('researchhub.fixture_audit_fault')
                    WHEN 'action' THEN NEW.action := 'unknown_fixture_action';
                    WHEN 'actor' THEN NEW.actor_id := NEW.actor_id + 1;
                    WHEN 'entity' THEN NEW.entity_id := NEW.entity_id + 10000;
                    WHEN 'timestamp' THEN NEW.occurred_at := NEW.occurred_at + interval '1 microsecond';
                    WHEN 'state' THEN NEW.new_data := NEW.new_data || '{"status":"scheduled"}'::jsonb;
                    WHEN 'extra' THEN NEW.new_data := NEW.new_data || '{"feedback":"fixture"}'::jsonb;
                END CASE;
                RETURN NEW;
            END
            $fixture$;
            CREATE TRIGGER fixture_tamper_mentor_audit BEFORE INSERT ON public.audit_logs
            FOR EACH ROW EXECUTE FUNCTION public.fixture_tamper_mentor_audit()
        """)
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        for fault, sqlstate, rule in (
            ("action", "23514", "rh010_audit_event"), ("actor", "42501", None),
            ("entity", "23514", "rh020_mentor_audit"), ("timestamp", "23514", "rh020_mentor_audit"),
            ("state", "23514", "rh020_mentor_audit"), ("extra", "23514", "rh020_mentor_audit"),
        ):
            execute(db, "SELECT set_config('researchhub.fixture_audit_fault', :fault, true)", fault=fault)
            reject(db, sqlstate, rule, COMPLETE, project=mentor.project, session=session,
                   version=1, feedback=PRIVATE_FEEDBACK)
    with mentor.owner.connect() as db:
        assert db.exec_driver_sql(SESSIONS).one()[4:7] == ("scheduled", None, 1)
        assert db.exec_driver_sql(AUDIT).one().action == "mentor_session_scheduled"
    print("RH020_L2_ATOMIC caller_rollback=true malformed_audit=6 session_delta=0 audit_delta=0")


def test_restricted_logins_cannot_use_raw_dml_or_elevate(mentor):
    with mentor.app.begin() as db:
        actor(db, mentor.advisor)
        for statement in (
            "INSERT INTO public.mentor_sessions (project_id) VALUES (1)",
            "UPDATE public.mentor_sessions SET feedback = 'fixture'",
            "DELETE FROM public.mentor_sessions",
            "SELECT changed_at FROM public.mentor_sessions",
            "SET ROLE rh_command", "SET ROLE rh_report", "SET ROLE rh_owner",
            "SELECT rh_private.mentor_lock_project(1)",
        ):
            reject(db, "42501", None, statement)
    with mentor.reader.begin() as db:
        assert db.exec_driver_sql("SELECT session_user").scalar_one() == "rh_credential_reader"
        reject(db, "42501", None, SCHEDULE, project=mentor.project, time=FUTURE)
        reject(db, "42501", None, FEEDBACK, project=mentor.project)
    with mentor.owner.connect() as db:
        assert db.exec_driver_sql("""
            SELECT relrowsecurity, relforcerowsecurity FROM pg_catalog.pg_class
            WHERE oid = 'public.mentor_sessions'::regclass
        """).one() == (True, True)
        assert db.exec_driver_sql("""
            SELECT count(*) FROM pg_proc p
            WHERE p.pronamespace = 'public'::regnamespace
               AND p.proname IN ('sp_schedule_mentor_session', 'sp_reschedule_mentor_session',
                                 'sp_complete_mentor_session', 'sp_cancel_mentor_session',
                                 'fn_completed_mentor_feedback')
               AND p.proowner = CASE p.prokind WHEN 'p' THEN 'rh_command'::regrole ELSE 'rh_report'::regrole END
               AND p.prosecdef AND p.proconfig @> ARRAY['search_path=pg_catalog, pg_temp', 'row_security=on']
               AND has_function_privilege('rh_app', p.oid, 'EXECUTE')
               AND NOT has_function_privilege('rh_credential_reader', p.oid, 'EXECUTE')
               AND NOT has_function_privilege('rh_observer', p.oid, 'EXECUTE')
        """).scalar_one() == 5
