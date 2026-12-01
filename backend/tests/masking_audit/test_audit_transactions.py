import json
from decimal import Decimal

import pytest
from sqlalchemy.exc import DBAPIError

from authorization.conftest import actor, migrate
from authorization.test_migrations import revision
from procedures.fixtures import PROJECT_INPUTS, approved_total, call, execute, leader, reject
from .audit_fixtures import EVENTS_SQL, command_specs, committed_events, invoke
from .conftest import RH009_HEAD

HEAD = "0020_audit_enforcement"


def test_five_command_business_and_exact_audit_commits(privacy_dataset):
    engine, manifest = privacy_dataset
    expected = committed_events(engine, manifest)
    project, app, member, task, expense = expected
    with engine.connect() as db:
        assert leader(db, project[3]) == project[0]
        assert execute(db, """
            SELECT project_id, opportunity_id, submitted_by, status FROM public.applications WHERE id=:a
        """, a=app[3]).one() == (app[5]["project_id"], app[5]["opportunity_id"], app[0], "submitted")
        assert execute(db, """
            SELECT member_role, ended_at FROM public.project_members WHERE project_id=:p AND user_id=:u
        """, p=member[3], u=member[5]["member_user_id"]).one() == ("member", None)
        assert execute(db, "SELECT status FROM public.tasks WHERE id=:t", t=task[3]).scalar_one() == "in_progress"
        assert execute(db, "SELECT status,decided_by FROM public.expenses WHERE id=:e", e=expense[3]).one() == (
            "approved", expense[0]
        )
        assert approved_total(db, expense[5]["budget_id"]) == Decimal("77.75")


def test_rollback_savepoint_and_rejected_commands_leave_no_audit(privacy_dataset):
    engine, manifest = privacy_dataset
    with engine.connect() as writer, engine.connect() as observer:
        specs = command_specs(observer, manifest)
        transaction = writer.begin()
        assert writer.exec_driver_sql("SELECT pg_backend_pid()").scalar_one() != observer.exec_driver_sql(
            "SELECT pg_backend_pid()"
        ).scalar_one()
        results = [invoke(writer, spec)[0] for spec in specs]
        writer.exec_driver_sql("RESET ROLE")
        assert writer.exec_driver_sql(EVENTS_SQL).all() == results
        assert observer.exec_driver_sql(EVENTS_SQL).all() == []
        transaction.rollback()
        assert observer.exec_driver_sql(EVENTS_SQL).all() == []
        assert execute(observer, "SELECT count(*) FROM public.projects WHERE id=:p", p=results[0][3]).scalar_one() == 0
        assert execute(observer, "SELECT count(*) FROM public.applications WHERE id=:a", a=results[1][3]).scalar_one() == 0
        assert execute(observer, """
            SELECT count(*) FROM public.project_members WHERE project_id=:p AND user_id=:u
        """, p=results[2][3], u=results[2][5]["member_user_id"]).scalar_one() == 0
        assert execute(observer, "SELECT status FROM public.tasks WHERE id=:t", t=results[3][3]).scalar_one() == "todo"
        assert execute(observer, "SELECT status FROM public.expenses WHERE id=:e", e=results[4][3]).scalar_one() == "pending"
        assert approved_total(observer, results[4][5]["budget_id"]) == Decimal("57.75")
        with writer.begin():
            actor(writer, None)
            reject(writer, "sp_create_project", "42501", **PROJECT_INPUTS)
            actor(writer, specs[0][1])
            reject(writer, "sp_create_project", "22023", **(PROJECT_INPUTS | {"title": ""}))
            savepoint = writer.begin_nested()
            undone = invoke(writer, specs[0])[0]
            savepoint.rollback()
            assert observer.exec_driver_sql(EVENTS_SQL).all() == []
            kept = invoke(writer, specs[0])[0]
        assert observer.exec_driver_sql(EVENTS_SQL).all() == [kept]
        assert execute(observer, "SELECT count(*) FROM public.projects WHERE id=:p", p=undone[3]).scalar_one() == 0
        assert leader(observer, kept[3]) == kept[0]
        print("AUDIT_TRANSACTION caller_rollback=5 savepoint_rollback=1 invalid_call=22023 unauthorized=42501")


def test_audit_validation_failure_rolls_back_business_mutation(privacy_dataset):
    engine, manifest = privacy_dataset
    with engine.begin() as db:
        specs = command_specs(db, manifest)
        db.exec_driver_sql("""
            CREATE FUNCTION public.fixture_invalid_audit() RETURNS trigger LANGUAGE plpgsql AS $fixture$
            BEGIN
                NEW.new_data := NEW.new_data || '{"fixture_marker": true}'::jsonb;
                RETURN NEW;
            END
            $fixture$
        """)
        db.exec_driver_sql("""
            CREATE TRIGGER fixture_invalid_payload BEFORE INSERT ON public.audit_logs
            FOR EACH ROW EXECUTE FUNCTION public.fixture_invalid_audit()
        """)
    with pytest.raises(DBAPIError) as failure, engine.begin() as db:
        invoke(db, specs[0])
    error = failure.value.orig
    assert (error.sqlstate, error.diag.constraint_name, error.diag.message_detail) == (
        "23514", "rh010_audit_event", "new_keys"
    )
    with engine.connect() as db:
        assert db.exec_driver_sql(EVENTS_SQL).all() == []
        assert execute(db, "SELECT count(*) FROM public.projects WHERE title=:title",
                       title=PROJECT_INPUTS["title"]).scalar_one() == 0
    print("AUDIT_TRANSACTION validator_failure=23514 committed_business_rows=0 committed_audit_rows=0")


def test_populated_history_survives_upgrade_downgrade_and_reupgrade(privacy_database):
    engine, manifest = privacy_database
    with engine.connect() as db:
        migrate(db, RH009_HEAD)
    assert len(committed_events(engine, manifest)) == 5
    with engine.connect() as db:
        history = db.exec_driver_sql("SELECT * FROM public.audit_logs ORDER BY id").all()
        db.rollback()
        for target, downgrade in ((HEAD, False), (RH009_HEAD, True), (HEAD, False)):
            migrate(db, target, downgrade=downgrade)
            assert revision(db) == target
            assert db.exec_driver_sql("SELECT * FROM public.audit_logs ORDER BY id").all() == history
            assert (db.exec_driver_sql("SELECT to_regclass('public.v_audit_events')").scalar_one() is not None) == (target == HEAD)
            db.rollback()
    print("AUDIT_MIGRATION 0018->0020->0018->0020 preserved_rows=5")


def test_historical_violation_preflight_reports_counts_without_values(privacy_database):
    engine, _ = privacy_database
    with engine.connect() as db:
        migrate(db, RH009_HEAD)
    with engine.begin() as db:
        subject = db.exec_driver_sql("SELECT min(id) FROM public.users").scalar_one()
        db.exec_driver_sql("""
            INSERT INTO public.audit_logs(actor_id,action,entity_type,entity_id,occurred_at,new_data)
            VALUES (%s,'unregistered','project',1,clock_timestamp(),'{"marker":"synthetic-never-report"}'),
                   (%s,'project_created','project',1,clock_timestamp(),'{"status":"planning","opportunity_id":null,"marker":true}'),
                   (%s,'project_created','project',9223372036854775807,clock_timestamp(),'{"status":"planning","opportunity_id":null}')
        """, (subject, subject, subject))
        before = db.exec_driver_sql("SELECT * FROM public.audit_logs ORDER BY id").all()
    with pytest.raises(DBAPIError) as failure, engine.connect() as db:
        migrate(db)
    error = failure.value.orig
    assert (error.sqlstate, error.diag.constraint_name) == ("23514", "rh010_audit_history")
    assert json.loads(error.diag.message_detail) == {"action": 1, "new_keys": 1, "entity_missing": 1}
    assert "synthetic-never-report" not in str(error)
    with engine.connect() as db:
        assert revision(db) == RH009_HEAD
        assert db.exec_driver_sql("SELECT * FROM public.audit_logs ORDER BY id").all() == before
    print("AUDIT_PREFLIGHT rejected=3 unchanged_history=True categories=action,new_keys,entity_missing")
