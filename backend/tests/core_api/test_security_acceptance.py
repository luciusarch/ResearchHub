"""RH-025 security, authorization, input hygiene, pool isolation and audit acceptance."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import base64
import json

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.tokens import AccessTokens
from app.auth.unit_of_work import bind_actor
from app.benchmark.dataset import migrate
from app.seed.loader import HEAD
from authentication.test_http import bearer
from integrity.fixtures import add_user
from procedures.fixtures import account_with_role


def _single_role_user(db, slug: str, role: str) -> int:
    uid = add_user(db, f"rh025-{slug}@example.invalid")
    db.execute(text("""
        INSERT INTO public.user_roles (user_id, role_id)
        SELECT :uid, id FROM public.roles WHERE code = :role
    """), {"uid": uid, "role": role})
    return uid


@pytest.fixture
def security_env(auth_api):
    with auth_api.db.begin() as db:
        migrate(db, HEAD)
        admin = _single_role_user(db, "admin", "admin")
        leader = _single_role_user(db, "leader", "student")
        outsider = _single_role_user(db, "outsider", "student")
        advisor = _single_role_user(db, "advisor", "advisor")
        coordinator = _single_role_user(db, "coordinator", "coordinator")
        evaluator = _single_role_user(db, "evaluator", "evaluator")
        auditor = _single_role_user(db, "auditor", "auditor")
        inactive = _single_role_user(db, "inactive", "student")
        db.execute(text("UPDATE public.users SET is_active = false WHERE id = :uid"), {"uid": inactive})
    client = auth_api.client()
    tokens = {
        "admin": bearer(auth_api.app.state.tokens.issue(admin)),
        "leader": bearer(auth_api.app.state.tokens.issue(leader)),
        "outsider": bearer(auth_api.app.state.tokens.issue(outsider)),
        "advisor": bearer(auth_api.app.state.tokens.issue(advisor)),
        "coordinator": bearer(auth_api.app.state.tokens.issue(coordinator)),
        "evaluator": bearer(auth_api.app.state.tokens.issue(evaluator)),
        "auditor": bearer(auth_api.app.state.tokens.issue(auditor)),
        "inactive": bearer(auth_api.app.state.tokens.issue(inactive)),
    }
    ids = {
        "admin": admin, "leader": leader, "outsider": outsider,
        "advisor": advisor, "coordinator": coordinator, "evaluator": evaluator,
        "auditor": auditor, "inactive": inactive,
    }
    return auth_api, client, ids, tokens


def test_rh025_catalog_security_definer_and_restricted_logins(security_env):
    api, _, _, _ = security_env
    with api.db.connect() as db:
        revision = db.execute(text("SELECT version_num FROM public.alembic_version")).scalar_one()
        assert revision == "0032_secure_administration"

        force_rls = db.execute(text("""
            SELECT count(*) FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relforcerowsecurity
        """)).scalar_one()
        assert force_rls == 20

        policies = db.execute(text("SELECT count(*) FROM pg_policies WHERE schemaname = 'public'")).scalar_one()
        assert policies == 98

        logins = db.execute(text("""
            SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb
            FROM pg_roles WHERE rolname IN ('rh_app', 'rh_credential_reader') ORDER BY rolname
        """)).mappings().all()
        assert len(logins) == 2
        for row in logins:
            assert row["rolsuper"] is False
            assert row["rolbypassrls"] is False
            assert row["rolcreaterole"] is False
            assert row["rolcreatedb"] is False

        # Audit all SECURITY DEFINER routines across managed schemas (safe search_path + managed owner + no PUBLIC EXECUTE)
        definers = db.execute(text("""
            SELECT n.nspname || '.' || p.proname AS name,
                   pg_get_userbyid(p.proowner) AS owner,
                   p.proconfig,
                   has_function_privilege('public', p.oid, 'EXECUTE') AS public_exec
            FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE p.prosecdef AND n.nspname NOT IN ('pg_catalog', 'information_schema')
            ORDER BY 1
        """)).mappings().all()
        assert len(definers) > 0
        allowed_owners = {
            "researchhub", "rh_owner", "rh_credential_owner", "rh_authz",
            "rh_command", "rh_mask", "rh_recommend", "rh_report", "rh_observer",
        }
        for fn in definers:
            cfg = fn["proconfig"] or []
            sp = [item for item in cfg if item.startswith("search_path=")]
            assert len(sp) == 1, f"Missing pinned search_path on {fn['name']}"
            assert sp[0].startswith("search_path=pg_catalog"), f"Unsafe search_path {sp[0]} on {fn['name']}"
            assert fn["owner"] in allowed_owners, f"Unexpected owner {fn['owner']} on {fn['name']}"
            assert fn["public_exec"] is False, f"PUBLIC EXECUTE granted on {fn['name']}"

    # Verify restricted rh_app cannot escalate, read password_hash, or UPDATE/DELETE audit_logs (exact SQLSTATE 42501)
    with api.app.state.engine.connect() as app_db:
        for stmt in (
            "SET ROLE rh_owner",
            "SELECT password_hash FROM public.users LIMIT 1",
            "UPDATE public.audit_logs SET action = 'tampered'",
            "DELETE FROM public.audit_logs",
        ):
            with pytest.raises(DBAPIError) as exc:
                app_db.execute(text(stmt))
            assert getattr(exc.value.orig, "sqlstate", None) == "42501", f"Expected 42501 for {stmt}"
            app_db.rollback()

    # Verify restricted rh_credential_reader cannot read domain tables directly (exact SQLSTATE 42501)
    with api.app.state.credentials_engine.connect() as cred_db:
        for stmt in ("SELECT id FROM public.projects LIMIT 1", "SELECT id, email FROM public.users LIMIT 1"):
            with pytest.raises(DBAPIError) as exc:
                cred_db.execute(text(stmt))
            assert getattr(exc.value.orig, "sqlstate", None) == "42501", f"Expected 42501 for {stmt}"
            cred_db.rollback()


def test_rh025_jwt_and_authentication_negative_matrix(security_env):
    api, client, ids, tokens = security_env
    valid_jwt = tokens["leader"]["Authorization"].split(" ", 1)[1]
    parts = valid_jwt.split(".")

    # 1. Tampered payload (claim modification)
    tampered_payload = base64.urlsafe_b64encode(
        json.dumps({"sub": str(ids["admin"]), "purpose": "access", "exp": 9999999999}).encode()
    ).decode().rstrip("=")
    tampered_jwt = f"{parts[0]}.{tampered_payload}.{parts[2]}"

    # 2. Unsupported algorithm (alg=none)
    none_header = base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode()).decode().rstrip("=")
    none_jwt = f"{none_header}.{parts[1]}."

    # 3. Wrong signature
    bad_sig_jwt = f"{parts[0]}.{parts[1]}.{'A' * len(parts[2])}"

    # 4. Expired token
    expired_jwt = AccessTokens(key=api.app.state.tokens.key, lifetime=-10).issue(ids["leader"])

    negative_headers = [
        ("missing", {}),
        ("malformed", {"Authorization": "Bearer not-a-jwt"}),
        ("tampered_claim", {"Authorization": f"Bearer {tampered_jwt}"}),
        ("alg_none", {"Authorization": f"Bearer {none_jwt}"}),
        ("bad_signature", {"Authorization": f"Bearer {bad_sig_jwt}"}),
        ("expired", {"Authorization": f"Bearer {expired_jwt}"}),
        ("inactive_account", tokens["inactive"]),
    ]
    for label, hdr in negative_headers:
        res = client.get("/api/v1/auth/me", headers=hdr)
        assert res.status_code == 401, f"{label} expected 401, got {res.status_code}"
        body = res.text
        assert "Traceback" not in body and "postgresql://" not in body and "password" not in body.lower()


@pytest.mark.parametrize("role", ["outsider", "advisor", "coordinator", "evaluator", "auditor"])
def test_rh025_rbac_and_object_level_negative_matrix(security_env, role):
    api, client, ids, tokens = security_env
    # Leader creates a private project
    created = client.post("/api/v1/projects", headers=tokens["leader"], json={
        "title": f"RH-025 Private Scope {role}",
        "summary": "Scope isolation verification.",
        "starts_at": "2026-12-06T07:30:00.000Z",
        "independent_team_limit": 4,
    })
    assert created.status_code == 201
    project_id = created.json()["project_id"]

    with api.db.connect() as db:
        before_audits = db.execute(text("SELECT count(*) FROM public.audit_logs")).scalar_one()

    # Non-admin roles denied on admin & observatory endpoints (exact 403)
    assert client.get("/api/v1/admin/summary", headers=tokens[role]).status_code == 403
    assert client.get("/api/v1/admin/users", headers=tokens[role]).status_code == 403
    assert client.get("/api/v1/observatory/catalog", headers=tokens[role]).status_code == 403
    assert client.post(f"/api/v1/admin/users/{ids['outsider']}/roles", headers=tokens[role], json={
        "role": "admin", "assigned": True,
    }).status_code == 403

    # Out-of-scope actor denied on private project & resource write
    if role == "outsider":
        assert client.get(f"/api/v1/projects/{project_id}", headers=tokens[role]).status_code == 404
        assert client.post(f"/api/v1/projects/{project_id}/resources", headers=tokens[role], json={
            "title": "Unauthorized Resource", "doi": "10.9999/rh025-unauth", "url": "https://example.invalid/u",
        }).status_code == 403

    with api.db.connect() as db:
        after_audits = db.execute(text("SELECT count(*) FROM public.audit_logs")).scalar_one()
    assert after_audits == before_audits


def test_rh025_input_safety_mass_assignment_and_error_hygiene(security_env):
    api, client, ids, tokens = security_env
    sqli_title = "RH025'; DROP TABLE projects; --"
    xss_summary = "<script>window.__rh025=1</script>Safe text"

    res = client.post("/api/v1/projects", headers=tokens["leader"], json={
        "title": sqli_title,
        "summary": xss_summary,
        "starts_at": "2026-12-06T07:30:00.000Z",
        "independent_team_limit": 4,
    })
    assert res.status_code == 201
    pid = res.json()["project_id"]

    # Literal persistence, JSON content-type, table intact
    detail = client.get(f"/api/v1/projects/{pid}", headers=tokens["leader"])
    assert detail.status_code == 200
    assert "application/json" in detail.headers.get("content-type", "")
    assert detail.json()["title"] == sqli_title
    assert detail.json()["summary"] == xss_summary

    # Mass assignment / actor spoofing fields rejected (422) because Pydantic schemas forbid extra fields
    spoof = client.post("/api/v1/projects", headers=tokens["leader"], json={
        "title": "Spoof Attempt",
        "summary": "Extra actor_id field",
        "starts_at": "2026-12-06T07:30:00.000Z",
        "independent_team_limit": 4,
        "actor_id": ids["admin"],
        "owner_id": ids["admin"],
    })
    assert spoof.status_code == 422

    # Invalid pagination & path identifiers -> 422 without traceback/DSN
    for url in [
        "/api/v1/opportunities?limit=0",
        "/api/v1/opportunities?limit=9999",
        "/api/v1/opportunities?offset=-1",
        "/api/v1/projects/not-an-int",
        "/api/v1/projects/0",
    ]:
        bad = client.get(url, headers=tokens["leader"])
        assert bad.status_code == 422, f"{url} expected 422, got {bad.status_code}"
        assert "Traceback" not in bad.text and "postgresql://" not in bad.text


def test_rh025_connection_pool_pid_reuse_and_append_only_audit(security_env):
    api, _, ids, _ = security_env
    # Sequential actor binding on the same physical connection (same pg_backend_pid)
    with api.app.state.engine.connect() as conn:
        with conn.begin():
            bind_actor(conn, ids["leader"])
            pid1, actor1 = conn.execute(text(
                "SELECT pg_backend_pid(), current_setting('researchhub.actor_id', true)"
            )).one()
            assert actor1 == str(ids["leader"])

        # After commit, transaction-local setting must be cleared
        with conn.begin():
            pid2, actor_cleared = conn.execute(text(
                "SELECT pg_backend_pid(), current_setting('researchhub.actor_id', true)"
            )).one()
            assert pid2 == pid1
            assert actor_cleared in (None, "")

        # After rollback on failed SQL, actor must not leak and rolled-back business/audit rows must not persist
        with api.db.connect() as obs:
            audits_before_rb = obs.execute(text("SELECT count(*) FROM public.audit_logs")).scalar_one()
        try:
            with conn.begin():
                bind_actor(conn, ids["admin"])
                conn.execute(text("SELECT 1 / 0"))
        except DBAPIError:
            pass
        with api.db.connect() as obs:
            assert obs.execute(text("SELECT count(*) FROM public.audit_logs")).scalar_one() == audits_before_rb

        with conn.begin():
            pid3, actor_after_err = conn.execute(text(
                "SELECT pg_backend_pid(), current_setting('researchhub.actor_id', true)"
            )).one()
            assert pid3 == pid1
            assert actor_after_err in (None, "")
            bind_actor(conn, ids["outsider"])
            assert conn.execute(text("SELECT current_setting('researchhub.actor_id', true)")).scalar_one() == str(ids["outsider"])

    # Concurrent different actors on separate pool connections stay isolated
    def probe(uid: int) -> str:
        with api.app.state.engine.connect() as c:
            with c.begin():
                bind_actor(c, uid)
                return c.execute(text("SELECT current_setting('researchhub.actor_id', true)")).scalar_one()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(probe, [ids["admin"], ids["leader"], ids["outsider"], ids["advisor"]]))
    assert results == [str(ids["admin"]), str(ids["leader"]), str(ids["outsider"]), str(ids["advisor"])]
