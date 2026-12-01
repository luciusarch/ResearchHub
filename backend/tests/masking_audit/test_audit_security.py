from collections import Counter

import pytest
from psycopg.types.json import Jsonb
from sqlalchemy.exc import DBAPIError

from authorization.conftest import actor
from authorization.test_boundaries import deny
from procedures.fixtures import PROJECT_INPUTS, account_with_role, call, execute
from .audit_fixtures import EVENTS_SQL

REPORT = "public.v_audit_events"


@pytest.fixture
def audit_sample(privacy_dataset):
    engine, _ = privacy_dataset
    with engine.begin() as db:
        student = account_with_role(db, "student")
        actor(db, student)
        call(db, "sp_create_project", **PROJECT_INPUTS)
    return engine


def test_sanitized_admin_report_and_role_revocation(audit_sample):
    engine = audit_sample
    with engine.begin() as db:
        subjects = {role: account_with_role(db, role) for role in ("admin", "auditor", "student")}
        subjects["coordinator"] = db.exec_driver_sql("""
            SELECT u.id FROM public.users u
            JOIN public.user_roles ur ON ur.user_id=u.id
            JOIN public.roles r ON r.id=ur.role_id
            WHERE u.is_active AND r.code='coordinator' AND NOT EXISTS (
                SELECT FROM public.user_roles ar JOIN public.roles admin ON admin.id=ar.role_id
                WHERE ar.user_id=u.id AND admin.code='admin'
            )
            ORDER BY u.id LIMIT 1
        """).scalar_one()
        execute(db, "INSERT INTO public.user_roles SELECT :u, id FROM public.roles WHERE code='auditor' ON CONFLICT DO NOTHING",
                u=subjects["admin"])
        expected = db.exec_driver_sql("SELECT id, actor_id, action, entity_type, entity_id, occurred_at FROM public.audit_logs").all()
        assert len(expected) == 1
        assert db.exec_driver_sql("""
            SELECT attname, format_type(atttypid, atttypmod) FROM pg_attribute
            WHERE attrelid='public.v_audit_events'::regclass AND attnum>0 AND NOT attisdropped ORDER BY attnum
        """).all() == [
            ("id", "bigint"), ("actor_id", "bigint"), ("action", "text"), ("entity_type", "text"),
            ("entity_id", "bigint"), ("occurred_at", "timestamp with time zone")
        ]
    for role, subject in (*subjects.items(), ("missing", None)):
        with engine.begin() as db:
            actor(db, subject)
            observed = db.exec_driver_sql(f"SELECT * FROM {REPORT}").all()
            assert observed == (expected if role == "admin" else [])
            print(f"AUDIT_REPORT actor_role={role} rows={len(observed)}")
    with engine.begin() as db:
        actor(db, subjects["admin"])
        deny(db, "SELECT old_data, new_data FROM public.audit_logs")
        for field in ("old_data", "new_data", "email", "phone", "password_hash", "token"):
            deny(db, f"SELECT {field} FROM {REPORT}", "42703")
    for update in (
        "UPDATE public.users SET is_active=false WHERE id=:uid",
        "UPDATE public.users SET is_active=true WHERE id=:uid",
        "DELETE FROM public.user_roles WHERE user_id=:uid AND role_id=(SELECT id FROM public.roles WHERE code='admin')",
    ):
        with engine.begin() as db:
            execute(db, update, uid=subjects["admin"])
        if update.startswith("UPDATE") and "is_active=true" in update:
            continue
        with engine.begin() as db:
            actor(db, subjects["admin"])
            assert db.exec_driver_sql(f"SELECT * FROM {REPORT}").all() == []
    with engine.begin() as db:
        db.exec_driver_sql("SET LOCAL SESSION AUTHORIZATION rh_observer")
        assert db.exec_driver_sql("SELECT count(*) FROM rh_observation.authorization_inventory").scalar_one() == 20
        deny(db, f"SELECT * FROM {REPORT}")
        deny(db, "SET ROLE rh_report")


def test_audit_append_only_privileges_and_defense_in_depth(audit_sample):
    engine = audit_sample
    operations = (
        "UPDATE public.audit_logs SET action = action",
        "DELETE FROM public.audit_logs",
        "TRUNCATE public.audit_logs",
        "WITH removed AS (DELETE FROM public.audit_logs RETURNING id) SELECT count(*) FROM removed",
    )
    with engine.connect() as db:
        before = db.exec_driver_sql(EVENTS_SQL).all()
    for role in ("rh_app", "rh_observer", "rh_report", "rh_mask", "rh_command"):
        with engine.begin() as db:
            db.exec_driver_sql(f"SET LOCAL SESSION AUTHORIZATION {role}")
            for sql in operations:
                deny(db, sql)
            if role != "rh_command":
                deny(db, "INSERT INTO public.audit_logs(action) VALUES ('project_created')")
            deny(db, "SELECT nextval('public.audit_logs_id_seq')")
            print(f"AUDIT_LOCK role={role} mutation_sqlstate=42501")
    with engine.begin() as db:
        for sql in operations:
            with pytest.raises(DBAPIError) as failure, db.begin_nested():
                db.exec_driver_sql(sql)
            assert failure.value.orig.sqlstate == "42501"
            assert failure.value.orig.diag.message_primary == "Audit history is append-only"
        assert db.exec_driver_sql(EVENTS_SQL).all() == before


def test_event_validation_rejects_malformed_payloads(privacy_dataset):
    engine, _ = privacy_dataset
    base = {"action": "project_created", "kind": "project", "entity": 1,
            "before": None, "after": {"status": "planning", "opportunity_id": None}}
    rejected = (
        ({"action": "unregistered"}, "action"),
        ({"kind": "task"}, "entity_type"),
        ({"entity": 0}, "entity_id"),
        ({"after": None}, "new_object"),
        ({"before": Jsonb(None)}, "unexpected_old"),
        ({"after": {"status": "planning", "opportunity_id": None, "token": "synthetic-marker"}}, "new_keys"),
        ({"after": {"status": "planning"}}, "new_keys"),
        ({"after": {"status": "planning", "opportunity_id": "123"}}, "payload_id"),
        ({"after": {"status": "planning", "opportunity_id": -1}}, "payload_id"),
        ({"after": {"status": "planning", "opportunity_id": 9223372036854775808}}, "payload_id"),
        ({"after": {"status": "planning", "opportunity_id": 1.5}}, "payload_id"),
        ({"after": ["planning", None]}, "new_object"),
        ({"after": {"status": {"description": "synthetic"}, "opportunity_id": None}}, "status"),
        ({"after": {"status": "archive", "opportunity_id": None}}, "status"),
        ({"after": {"status": "synthetic free text", "opportunity_id": None}}, "status"),
        ({"after": {"status": "X" * 512, "opportunity_id": None}}, "payload_size"),
        ({"action": "member_added", "after": {"member_user_id": 1, "reactivated": "false"}}, "boolean"),
        ({"action": "member_added", "after": {"member_user_id": 1, "reactivated": None}}, "boolean"),
        ({"action": "application_submitted", "kind": "application",
          "after": {"status": "submitted", "project_id": 1, "opportunity_id": None}}, "payload_id"),
        ({"action": "task_status_changed", "kind": "task", "after": {"status": "todo"}}, "old_object"),
        ({"action": "task_status_changed", "kind": "task", "before": {"status": "todo", "password_hash": "synthetic"},
          "after": {"status": "done"}}, "old_keys"),
        ({"action": "expense_approved", "kind": "expense", "before": {"status": "done"},
          "after": {"status": "approved", "budget_id": 1}}, "status"),
    )
    insert = """
        INSERT INTO public.audit_logs(actor_id, action, entity_type, entity_id, occurred_at, old_data, new_data)
        VALUES (%s, %s, %s, %s, statement_timestamp(), %s, %s)
    """

    def bind(subject, data):
        before, after = data["before"], data["after"]
        return (subject, data["action"], data["kind"], data["entity"],
                Jsonb(before) if isinstance(before, dict) else before,
                Jsonb(after) if after is not None else None)

    with engine.begin() as db:
        subject = account_with_role(db, "student")
        other = account_with_role(db, "student", except_user=subject)
        db.exec_driver_sql("SET LOCAL ROLE rh_command")
        db.exec_driver_sql("SELECT set_config('researchhub.actor_id', %s, true)", (str(subject),))
        for changes, reason in rejected:
            with pytest.raises(DBAPIError) as failure, db.begin_nested():
                db.exec_driver_sql(insert, bind(subject, base | changes))
            error = failure.value.orig
            assert (error.sqlstate, error.diag.constraint_name, error.diag.message_detail) == (
                "23514", "rh010_audit_event", reason
            )
        for sql, values, state, constraint in (
            (insert, bind(other, base), "42501", None),
            (insert.replace("statement_timestamp()", "statement_timestamp() - interval '1 second'"),
             bind(subject, base), "23514", "rh010_audit_clock"),
            (insert, bind(subject, base | {"entity": 9223372036854775807}), "23514", "rh010_audit_entity"),
        ):
            with pytest.raises(DBAPIError) as failure, db.begin_nested():
                db.exec_driver_sql(sql, values)
            assert (failure.value.orig.sqlstate, failure.value.orig.diag.constraint_name) == (state, constraint)
    with engine.connect() as db:
        assert db.exec_driver_sql(EVENTS_SQL).all() == []
    print(f"AUDIT_VALIDATION variants={len(rejected)} classifications={dict(Counter(reason for _, reason in rejected))}")
