"""Exercise the restricted startup gate and the L3 API over a fresh TCP process."""

from contextlib import contextmanager
import os
import re
from secrets import token_urlsafe
import subprocess
import sys
from time import monotonic, sleep

from fastapi.testclient import TestClient
import httpx
import pytest

from app.auth.passwords import hash_password
from app.benchmark.dataset import migrate
from app.main import create_app
from app.seed.loader import HEAD
from integrity.fixtures import add_advisor, add_project, add_user, execute


@pytest.mark.parametrize("ddl", [
    "GRANT INSERT (title) ON public.research_resources TO rh_app",
    "GRANT UPDATE (scheduled_at) ON public.mentor_sessions TO rh_app",
    "GRANT SELECT (feedback) ON public.mentor_sessions TO rh_credential_reader",
    "GRANT EXECUTE ON FUNCTION public.fn_completed_mentor_feedback(bigint) TO PUBLIC",
    "GRANT EXECUTE ON FUNCTION public.fn_completed_mentor_feedback(bigint) TO rh_credential_reader",
    "GRANT EXECUTE ON PROCEDURE public.sp_cancel_mentor_session(bigint,bigint,bigint) TO rh_observer",
    "GRANT EXECUTE ON PROCEDURE public.sp_cancel_mentor_session(bigint,bigint,bigint) TO rh_app WITH GRANT OPTION",
    "REVOKE EXECUTE ON PROCEDURE public.sp_cancel_mentor_session(bigint,bigint,bigint) FROM rh_app",
    "REVOKE SELECT (edit_version) ON public.research_resources FROM rh_app",
    "ALTER FUNCTION public.fn_completed_mentor_feedback(bigint) OWNER TO rh_owner",
    "ALTER FUNCTION public.fn_completed_mentor_feedback(bigint) SECURITY INVOKER",
    "ALTER FUNCTION public.fn_completed_mentor_feedback(bigint) SET search_path TO public",
    "ALTER FUNCTION public.fn_completed_mentor_feedback(bigint) SET row_security TO off",
    "DROP PROCEDURE public.sp_cancel_mentor_session(bigint,bigint,bigint)",
    "CREATE PROCEDURE public.sp_cancel_mentor_session(integer) LANGUAGE sql AS 'SELECT 1'",
], ids=[
    "resource-write", "session-write", "reader-data", "public-call", "reader-call", "observer-call",
    "grant-option", "missing-grant", "missing-version-read", "wrong-owner", "invoker", "search-path",
    "rls-off", "missing-signature", "overload",
])
def test_rh020_startup_fails_closed_on_catalog_drift(auth_api, ddl):
    with auth_api.db.connect() as db:
        migrate(db, HEAD)
    with auth_api.db.begin() as db:
        db.exec_driver_sql(ddl)
    with pytest.raises(RuntimeError, match="Required restricted PostgreSQL authentication connections unavailable"):
        with TestClient(create_app(auth_api.settings)) as client:
            client.get("/health/ready")


def test_rh020_preserves_supported_historical_startup_contracts(auth_api):
    revisions = (
        "0022_authentication_access", "0024_recommendation_scoring", "0025_team_builder_reads",
        "0026_team_builder_context", "0027_library_resource_commands", "0028_mentor_session_commands",
        "0029_library_version_read", "0030_library_runtime_contract", HEAD,
    )
    for revision in revisions:
        with auth_api.db.connect() as db:
            migrate(db, revision)
        try:
            with TestClient(create_app(auth_api.settings)) as client:
                assert client.get("/health/ready").status_code == 200, revision
        except RuntimeError:
            pytest.fail(f"Restricted startup failed at {revision}.", pytrace=False)
    print(f"RH020_STARTUP compatible_revisions={len(revisions)} current={HEAD}")


@contextmanager
def restricted_process(settings, log_path):
    env = os.environ | {
        "APP_ENV": "testing", "AUTH_ENABLED": "true",
        "POSTGRES_HOST": settings.postgres_host, "POSTGRES_PORT": str(settings.postgres_port),
        "POSTGRES_DB": settings.postgres_db, "POSTGRES_USER": settings.postgres_user,
        "POSTGRES_PASSWORD": settings.postgres_password.get_secret_value(),
        "AUTH_CREDENTIALS_PASSWORD": settings.auth_credentials_password.get_secret_value(),
        "AUTH_SIGNING_KEY": settings.auth_signing_key.get_secret_value(),
    }
    with log_path.open("wb") as log, subprocess.Popen([
        sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory", "--host", "127.0.0.1",
        "--port", "0", "--no-access-log", "--no-proxy-headers",
    ], env=env, stdout=log, stderr=subprocess.STDOUT) as process:
        try:
            deadline = monotonic() + 15
            while monotonic() < deadline and process.poll() is None:
                output = log_path.read_text(encoding="utf-8")
                bound = re.search(r"Uvicorn running on http://127\.0\.0\.1:([0-9]+)", output)
                if bound and "Application startup complete." in output:
                    print("RH020_TCP application_startup=complete bind=loopback transport=tcp access_log=disabled")
                    yield f"http://127.0.0.1:{bound[1]}"
                    break
                sleep(0.05)
            else:
                pytest.fail("Restricted Uvicorn did not complete startup on loopback.")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def fixture_login(db, actor, role):
    email = f"l3-tcp-{actor}@example.invalid"
    user = add_user(db, email)
    password = token_urlsafe(32)
    execute(db, "UPDATE public.users SET password_hash=:encoded WHERE id=:id",
            encoded=hash_password(password), id=user)
    execute(db, """
        INSERT INTO public.user_roles (user_id,role_id)
        SELECT :id,id FROM public.roles WHERE code=:role
    """, id=user, role=role)
    return user, {"email": email, "password": password}


def test_actual_restricted_uvicorn_tcp_library_and_mentor(auth_api, tmp_path):
    api = auth_api
    with api.db.connect() as db:
        migrate(db, HEAD)
    with api.db.begin() as db:
        project = add_project(db, api.user, state="active")
        advisor, advisor_login = fixture_login(db, "advisor", "advisor")
        _, outsider_login = fixture_login(db, "outsider", "student")
        _, admin_login = fixture_login(db, "admin", "admin")
        add_advisor(db, project, advisor)
    root = f"/api/v1/projects/{project}"
    with restricted_process(api.settings, tmp_path / "uvicorn.log") as url, httpx.Client(
        base_url=url, timeout=8, trust_env=False,
    ) as client:
        def call(method, path, status, auth=None, data=None):
            headers = {"Authorization": f"Bearer {auth}"} if auth else {}
            response = client.request(method, path, headers=headers, json=data)
            assert response.status_code == status, (method, path, response.status_code)
            return response.json()

        assert call("GET", "/health/live", 200) == {"status": "alive"}
        assert call("GET", "/health/ready", 200) == {"status": "ready"}
        with api.db.connect() as db:
            assert db.exec_driver_sql("""
                SELECT DISTINCT usename FROM pg_catalog.pg_stat_activity
                WHERE datname=current_database() AND usename IN ('rh_app','rh_credential_reader')
                ORDER BY usename
            """).scalars().all() == ["rh_app", "rh_credential_reader"]
        leader, mentor, outsider, admin = (
            call("POST", "/api/v1/auth/login", 200, data=credentials)["access_token"]
            for credentials in ({"email": api.email, "password": api.password}, advisor_login, outsider_login, admin_login)
        )
        assert int(call("GET", "/api/v1/auth/me", 200, leader)["id"]) == api.user
        assert int(call("GET", "/api/v1/auth/me", 200, mentor)["id"]) == advisor
        assert call("GET", root + "/library-resources", 200, leader)["can_write"]
        created = call("POST", root + "/resources", 201, leader,
                       {"title": "Synthetic TCP source", "doi": "10.1234/l3-tcp"})
        resource_path = f"{root}/resources/{created['resource_id']}"
        assert call("PATCH", resource_path, 200, leader,
                    {"title": "Updated TCP source", "expected_version": created["edit_version"]}) == {"edit_version": "2"}
        library = call("GET", root + "/library-resources", 200, leader)["items"]
        assert [(item["id"], item["edit_version"]) for item in library] == [(created["resource_id"], "2")]
        assignments = call("GET", "/api/v1/mentor/assigned-projects", 200, mentor)["items"]
        assert [item["project_id"] for item in assignments] == [str(project)]
        session = call("POST", root + "/mentor-sessions", 201, mentor, {"scheduled_at": "2090-01-01T12:00:00Z"})
        assert call("POST", f"{root}/mentor-sessions/{session['session_id']}/complete", 200, mentor,
                    {"expected_version": session["session_version"], "feedback": "Synthetic TCP feedback"}) == {
            "session_version": "2",
        }
        feedback = call("GET", root + "/mentor-feedback", 200, leader)["items"]
        assert feedback == [{"session_id": session["session_id"], "scheduled_at": "2090-01-01T12:00:00Z",
                             "feedback": "Synthetic TCP feedback"}]
        call("GET", root + "/library-resources", 404, outsider)
        call("GET", root + "/mentor-feedback", 404, outsider)
        call("POST", root + "/mentor-sessions", 403, outsider, {"scheduled_at": "2090-01-01T12:00:00Z"})
        call("GET", root + "/library-resources", 401)
        assert call("GET", "/api/v1/admin/audit-events", 200, admin)["items"] == []
    print(f"RH020_TCP revision={HEAD} roles=rh_app,rh_credential_reader live=200 ready=200 login=200 me=200 "
          "library=200 create=201 edit=200 assignments=200 schedule=201 complete=200 feedback=200 denied=401,403,404")
