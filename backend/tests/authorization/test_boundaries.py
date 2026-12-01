from secrets import token_urlsafe
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from procedures.fixtures import PROJECT_INPUTS, call, execute, fixture_id, leader
from .conftest import actor


@pytest.fixture
def runtime_settings(authorization_engine):
    engine = authorization_engine
    username = f"rh009_login_{uuid4().hex}"
    password = token_urlsafe(32)
    with engine.begin() as admin:
        with admin.connection.driver_connection.cursor() as cursor:
            try:
                cursor.execute(sql.SQL("CREATE ROLE {} LOGIN NOINHERIT PASSWORD {}").format(
                    sql.Identifier(username), sql.Literal(password)
                ))
            except psycopg.Error:
                pytest.fail("Could not create disposable restricted login", pytrace=False)
        admin.exec_driver_sql(f'GRANT rh_app TO "{username}" WITH INHERIT TRUE, SET TRUE, ADMIN FALSE')
    try:
        yield Settings(postgres_db=engine.url.database, postgres_user=username, postgres_password=password)
    finally:
        with engine.begin() as admin:
            admin.exec_driver_sql(f'DROP ROLE "{username}"')


def deny(connection, statement, state="42501"):
    with pytest.raises(DBAPIError) as failure, connection.begin_nested():
        connection.exec_driver_sql(statement)
    assert failure.value.orig.sqlstate == state
    print(f"BOUNDARY sqlstate={state} statement={statement}")


@pytest.mark.anyio
async def test_direct_restricted_login_pool_and_privilege_boundary(api_client, runtime_settings, authorization_engine):
    app, client = api_client
    pg = app.state.engine
    with authorization_engine.connect() as admin:
        first, second = admin.exec_driver_sql(
            "SELECT id FROM public.users WHERE is_active ORDER BY id LIMIT 2"
        ).scalars().all()
    assert (await client.get("/health/live")).json() == {"status": "alive"}
    assert (await client.get("/health/ready")).json() == {"status": "ready"}

    with pg.begin() as connection:
        session, current, pid, superuser, bypass = connection.exec_driver_sql("""
            SELECT session_user, current_user, pg_backend_pid(), rolsuper, rolbypassrls
            FROM pg_roles WHERE rolname = current_user
        """).one()
        assert session == current == runtime_settings.postgres_user and not superuser and not bypass
        execute(connection, "SELECT set_config('researchhub.actor_id', :id, true)", id=str(first))
        assert connection.exec_driver_sql("SELECT id FROM public.users").scalars().all() == [first]
        for statement in (
            "SET ROLE rh_owner", "SET ROLE rh_command", "SET ROLE rh_report", "SET ROLE rh_mask",
            'CREATE ROLE rh009_must_not_exist', f'GRANT rh_command TO "{current}"',
            "CREATE TABLE public.rh009_must_not_exist (id bigint)",
            "ALTER TABLE public.users DISABLE ROW LEVEL SECURITY",
            "INSERT INTO public.roles(code) VALUES ('rh009_invalid')",
            "UPDATE public.tasks SET project_id = 1 WHERE id = 1",
            "DELETE FROM public.project_members", "TRUNCATE public.projects",
            "SELECT a.old_data FROM public.audit_logs a",
            "INSERT INTO public.audit_logs(actor_id) VALUES (1)",
            "SELECT u.id FROM public.users u WHERE u.email IS NOT NULL",
            "SELECT u.id FROM public.users u JOIN public.user_roles r ON r.user_id = u.id AND u.phone IS NOT NULL",
            "SELECT (SELECT password_hash FROM public.users LIMIT 1)",
            "SELECT public.rh006_has_role(1, ARRAY['admin'], false)",
            "SELECT rh_private.report_budget(1)",
            "SELECT * FROM public.recommendation_profiles",
        ):
            deny(connection, statement)
        with connection.begin_nested() as savepoint:
            execute(connection, "SELECT set_config('researchhub.actor_id', :id, true)", id=str(second))
            assert connection.exec_driver_sql("SELECT id FROM public.users").scalars().all() == [second]
            savepoint.rollback()
        assert connection.exec_driver_sql("SELECT id FROM public.users").scalars().all() == [first]

    with pg.connect() as connection:
        transaction = connection.begin()
        assert connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one() == pid
        assert connection.exec_driver_sql("SELECT id FROM public.users").all() == []
        execute(connection, "SELECT set_config('researchhub.actor_id', :id, true)", id=str(second))
        assert connection.exec_driver_sql("SELECT id FROM public.users").scalars().all() == [second]
        transaction.rollback()
    with pytest.raises(DBAPIError) as failure, pg.begin() as connection:
        call(connection, "sp_create_project", **PROJECT_INPUTS)
    assert failure.value.orig.sqlstate == "42501"
    with pg.begin() as connection:
        assert connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one() == pid
        assert connection.exec_driver_sql("SELECT id FROM public.users").all() == []

    with pg.begin() as a, pg.begin() as b:
        assert a.exec_driver_sql("SELECT pg_backend_pid()").scalar_one() != b.exec_driver_sql(
            "SELECT pg_backend_pid()"
        ).scalar_one()
        execute(a, "SELECT set_config('researchhub.actor_id', :id, true)", id=str(first))
        execute(b, "SELECT set_config('researchhub.actor_id', :id, true)", id=str(second))
        assert a.exec_driver_sql("SELECT id FROM public.users").scalars().all() == [first]
        assert b.exec_driver_sql("SELECT id FROM public.users").scalars().all() == [second]
    print(f"POOL direct_login=rh009_login_* effective=restricted actor_a={first} actor_b={second} reused_pid={pid}")


@pytest.fixture
def settings(runtime_settings):
    return runtime_settings


def test_shadowing_and_row_security_setting_do_not_change_command_scope(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.connect() as connection:
        subject = fixture_id(connection, manifest, "project_creator", "user_id")
    with engine.begin() as connection:
        actor(connection, subject)
        connection.exec_driver_sql("CREATE TEMP TABLE users (id bigint, is_active boolean) ON COMMIT DROP")
        connection.exec_driver_sql("CREATE TEMP TABLE audit_logs (id bigint) ON COMMIT DROP")
        connection.exec_driver_sql("SET LOCAL search_path = pg_temp, public")
        connection.exec_driver_sql("SET LOCAL row_security = off")
        deny(connection, "SELECT id FROM public.users")
        result = call(connection, "sp_create_project", **PROJECT_INPUTS)
        assert connection.exec_driver_sql("SELECT id FROM pg_temp.audit_logs").all() == []
    with engine.connect() as connection:
        assert leader(connection, result["project_id"]) == subject
        assert connection.exec_driver_sql("SELECT action FROM public.audit_logs").scalars().all() == [
            "project_created"
        ]


def test_command_write_policies_reject_wrong_actor_and_lock_only_updates(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.begin() as connection:
        subject = fixture_id(connection, manifest, "project_creator", "user_id")
        project = fixture_id(connection, manifest, "fan_out", "project_id")
        actor(connection, subject)
        connection.exec_driver_sql("RESET ROLE")
        connection.exec_driver_sql("SET LOCAL ROLE rh_command")
        deny(connection, f"UPDATE public.user_roles SET user_id = user_id WHERE user_id = {subject}")
        deny(connection, f"""
            INSERT INTO public.audit_logs(actor_id, action, entity_type, entity_id, occurred_at)
            VALUES ({subject}, 'unsupported', 'project', {project}, statement_timestamp())
        """, "23514")
        deny(connection, f"""
            INSERT INTO public.audit_logs(actor_id, action, entity_type, entity_id, occurred_at, new_data)
            VALUES ({subject + 1}, 'project_created', 'project', {project}, statement_timestamp(),
                    '{{"status":"planning","opportunity_id":null}}')
        """)
        deny(connection, f"""
            UPDATE public.project_members SET member_role = 'member'
            WHERE project_id = {project}
        """)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM public.audit_logs").scalar_one() == 0


def test_multi_role_union_draft_scope_and_membership_revocation(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "fan_out", "project_id")
        outsider = fixture_id(connection, manifest, "cross_project_access", "outside_project_id")
        subject = execute(connection, """
            SELECT user_id FROM public.project_members
            WHERE project_id = :project AND ended_at IS NULL AND member_role = 'member'
            ORDER BY user_id LIMIT 1
        """, project=project).scalar_one()
        application = execute(connection, """
            SELECT id FROM public.applications WHERE project_id = :project
        """, project=project).scalar_one()
        execute(connection, "INSERT INTO public.user_roles SELECT :u, id FROM public.roles WHERE code='evaluator'",
                u=subject)
        execute(connection, """
            INSERT INTO public.application_evaluations(application_id, evaluator_id, score, feedback)
            VALUES (:app, :actor, 17.00, 'synthetic own draft')
        """, app=application, actor=subject)

    with engine.begin() as connection:
        actor(connection, subject)
        assert execute(connection, "SELECT id FROM public.projects WHERE id IN (:p, :other)",
                       p=project, other=outsider).scalars().all() == [project]
        assert execute(connection, "SELECT id FROM public.applications WHERE id=:id", id=application).scalar_one() == application
        assert connection.exec_driver_sql("""
            SELECT evaluator_id, score, feedback FROM public.application_evaluations
        """).all() == [(subject, 17, "synthetic own draft")]

    with engine.begin() as connection:
        execute(connection, """
            DELETE FROM public.user_roles WHERE user_id = :uid AND role_id =
                (SELECT id FROM public.roles WHERE code = 'evaluator')
        """, uid=subject)
        execute(connection, """
            UPDATE public.tasks SET assignee_id = NULL
            WHERE project_id = :p AND assignee_id = :uid AND status IN ('todo', 'in_progress', 'review')
        """, p=project, uid=subject)
        execute(connection, """
            UPDATE public.project_members SET ended_at = statement_timestamp()
            WHERE project_id = :p AND user_id = :uid
        """, p=project, uid=subject)
    with engine.begin() as connection:
        actor(connection, subject)
        assert execute(connection, "SELECT id FROM public.projects WHERE id=:id", id=project).all() == []
        assert execute(connection, "SELECT id FROM public.applications WHERE id=:id", id=application).all() == []
        assert connection.exec_driver_sql("SELECT evaluator_id FROM public.application_evaluations").all() == []
    with engine.begin() as connection:
        execute(connection, "UPDATE public.users SET is_active=false WHERE id=:id", id=subject)
    with engine.begin() as connection:
        actor(connection, subject)
        assert connection.exec_driver_sql("SELECT id FROM public.users").all() == []
