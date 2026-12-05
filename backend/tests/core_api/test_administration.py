"""Exercise native administration using the existing restricted HTTP fixture."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.unit_of_work import bind_actor
from app.benchmark.dataset import migrate
from app.seed.loader import HEAD
from authentication.test_http import bearer
from procedures.fixtures import account_with_role

ADMIN = "/api/v1/admin"


@pytest.fixture
def administration(auth_api):
    with auth_api.db.begin() as db:
        migrate(db, HEAD)
        actor = account_with_role(db, "admin")
    client = auth_api.client()
    headers = bearer(auth_api.app.state.tokens.issue(actor))
    return auth_api, client, actor, headers


@pytest.mark.parametrize("role", ["student", "advisor", "coordinator", "evaluator", "auditor"])
def test_administration_denies_non_admin_roles(administration, role):
    api, client, _, _ = administration
    from integrity.fixtures import add_user

    with api.db.begin() as db:
        subject = add_user(db, "limited-administration@example.invalid")
        db.execute(text("INSERT INTO user_roles(user_id,role_id) SELECT :id,id FROM roles WHERE code=:role"),
                   {"id": subject, "role": role})
    headers = bearer(api.app.state.tokens.issue(subject))
    assert client.get(ADMIN + "/users", headers=headers).status_code == 403
    assert client.post(f"{ADMIN}/users/{api.user}/roles", headers=headers,
                       json={"role": "admin", "assigned": True}).status_code == 403


def test_administration_role_audit_and_current_permissions(administration):
    api, client, actor, headers = administration
    subject = bearer(api.app.state.tokens.issue(api.user))
    path = f"{ADMIN}/users/{api.user}/roles"
    assert client.get(ADMIN + "/summary").status_code == 401
    response = client.get(f"{ADMIN}/users?user_id={api.user}&role=student", headers=headers)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert set(response.json()["items"][0]) == {"id", "display_name", "is_active", "created_at", "roles"}
    assert client.post(path, headers=headers, json={"role": "admin", "assigned": True}).status_code == 200
    assert client.get(ADMIN + "/summary", headers=subject).status_code == 200
    assert client.post(path, headers=headers, json={"role": "admin", "assigned": True}).status_code == 409
    assert client.post(path, headers=headers, json={"role": "superuser", "assigned": True}).status_code == 422
    assert client.post(path, headers=headers, json={"role": "admin", "assigned": False, "actor": 1}).status_code == 422
    assert client.post(f"{ADMIN}/users/{actor}/roles", headers=headers,
                       json={"role": "admin", "assigned": False}).status_code == 409
    assert client.post(path, headers=headers, json={"role": "admin", "assigned": False}).status_code == 200
    assert client.get(ADMIN + "/summary", headers=subject).status_code == 403
    events = client.get(ADMIN + "/audit-events?action=user_role_revoked", headers=headers)
    assert events.status_code == 200 and events.headers["cache-control"] == "no-store"
    assert len(events.json()["items"]) == 1
    with api.db.connect() as db:
        history = db.execute(text("""
            SELECT action,old_data,new_data FROM audit_logs
            WHERE entity_type='user' AND entity_id=:id ORDER BY id
        """), {"id": api.user}).all()
    assert history == [("user_role_assigned", None, {"role": "admin"}),
                       ("user_role_revoked", None, {"role": "admin"})]


def test_administration_active_status_and_existing_token_policy(administration):
    api, client, actor, headers = administration
    subject = bearer(api.app.state.tokens.issue(api.user))
    path = f"{ADMIN}/users/{api.user}/status"
    assert client.patch(f"{ADMIN}/users/{actor}/status", headers=headers,
                        json={"expected_active": True, "is_active": False}).status_code == 409
    assert client.patch(path, headers=headers, json={"expected_active": True, "is_active": False}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=subject).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": api.email, "password": api.password}).status_code == 401
    assert client.patch(path, headers=headers, json={"expected_active": True, "is_active": False}).status_code == 409
    assert client.patch(path, headers=headers, json={"expected_active": False, "is_active": True}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=subject).status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": api.email, "password": api.password}).status_code == 200


def test_own_password_changes_with_one_secret_free_audit(administration):
    from secrets import token_urlsafe

    api, client, _, _ = administration
    subject = bearer(api.app.state.tokens.issue(api.user))
    new_password = token_urlsafe(24)
    form = {"email": api.email, "current_password": api.password, "new_password": new_password}
    assert client.post("/api/v1/me/password", json=form).status_code == 401
    assert client.post("/api/v1/me/password", headers=subject,
                       json={**form, "current_password": "incorrect"}).status_code == 403
    response = client.post("/api/v1/me/password", headers=subject, json=form)
    assert response.status_code == 200 and response.json() == {"changed": True}
    assert response.headers["cache-control"] == "no-store"
    assert client.post("/api/v1/auth/login", json={"email": api.email, "password": api.password}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": api.email, "password": new_password}).status_code == 200
    with api.db.connect() as db:
        event = db.execute(text("""
            SELECT actor_id,entity_id,old_data,new_data FROM audit_logs WHERE action='password_changed'
        """)).one()
    assert tuple(event) == (api.user, api.user, None, {})


def test_administration_same_role_race_and_savepoint(administration):
    api, _, actor, _ = administration
    statement = text("CALL public.sp_admin_set_role(:target,'auditor',true)")
    params = {"target": api.user}
    with api.app.state.engine.begin() as db:
        bind_actor(db, actor)
        with db.begin_nested() as savepoint:
            db.execute(statement, params)
            savepoint.rollback()
    barrier = Barrier(2)

    def attempt():
        try:
            with api.app.state.engine.begin() as db:
                bind_actor(db, actor)
                barrier.wait(timeout=5)
                db.execute(statement, params)
            return "committed"
        except DBAPIError as error:
            return error.orig.sqlstate

    # The authentication fixture starts with a one-connection pool.
    from app.db.session import build_engine
    from unittest.mock import patch

    engine = build_engine(api.settings.model_copy(update={"postgres_pool_size": 2}))
    try:
        with patch.object(api.app.state, "engine", engine), ThreadPoolExecutor(max_workers=2) as executor:
            assert sorted(executor.map(lambda _: attempt(), range(2))) == ["P2001", "committed"]
    finally:
        engine.dispose()
    with api.db.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM audit_logs WHERE action='user_role_assigned'")) == 1


def test_administration_login_acl_and_forced_rls(administration):
    api, _, _, _ = administration
    with api.db.connect() as db:
        result = db.exec_driver_sql("""
            SELECT has_any_column_privilege('rh_app','public.users','INSERT,UPDATE'),
                   has_table_privilege('rh_app','public.user_roles','INSERT,UPDATE,DELETE'),
                   has_column_privilege('rh_app','public.users','password_hash','SELECT'),
                   has_function_privilege('rh_credential_reader','public.sp_admin_set_role(bigint,text,boolean)','EXECUTE'),
                   pg_has_role('rh_app','rh_command','SET'),
                   (SELECT relforcerowsecurity FROM pg_class WHERE oid='public.users'::regclass),
                   (SELECT relforcerowsecurity FROM pg_class WHERE oid='public.user_roles'::regclass)
        """).one()
    assert tuple(result) == (False, False, False, False, False, True, True)


@pytest.mark.parametrize("change", ["role", "state"])
def test_administration_competing_admin_removals_keep_a_live_admin(administration, change):
    from app.db.session import build_engine

    api, _, actor, _ = administration
    with api.db.begin() as db:
        db.execute(text("""
            DELETE FROM user_roles ur USING roles r
            WHERE ur.role_id=r.id AND r.code='admin' AND ur.user_id<>:actor
        """), {"actor": actor})
        db.execute(text("""
            INSERT INTO user_roles(user_id,role_id) SELECT :id,id FROM roles WHERE code='admin'
        """), {"id": api.user})
    engine = build_engine(api.settings.model_copy(update={"postgres_pool_size": 2}))
    barrier = Barrier(2)
    command = text("CALL public.sp_admin_set_role(:id,'admin',false)" if change == "role" else
                   "CALL public.sp_admin_set_account_status(:id,true,false)")

    def attempt(pair):
        subject, target = pair
        try:
            with engine.begin() as db:
                bind_actor(db, subject)
                barrier.wait(timeout=5)
                db.execute(command, {"id": target})
            return "committed"
        except DBAPIError as error:
            return error.orig.sqlstate

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            actual = list(executor.map(attempt, [(actor, api.user), (api.user, actor)]))
        assert sorted(actual) == ["42501", "committed"]
    finally:
        engine.dispose()
    with api.db.connect() as db:
        assert db.scalar(text("""
            SELECT count(*) FROM users u JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON ur.role_id=r.id
            WHERE u.is_active AND r.code='admin'
        """)) == 1
        assert db.scalar(text("SELECT count(*) FROM audit_logs WHERE entity_type='user'")) == 1


def test_administration_audit_failure_rolls_back_role(administration):
    api, client, _, headers = administration
    with api.db.begin() as db:
        db.exec_driver_sql("""
            CREATE FUNCTION public.rh023_fixture_reject_audit() RETURNS trigger LANGUAGE plpgsql
            AS $$ BEGIN RAISE EXCEPTION USING ERRCODE='23514', MESSAGE='Synthetic audit failure'; END $$;
            CREATE TRIGGER rh023_fixture_audit BEFORE INSERT ON public.audit_logs
              FOR EACH ROW WHEN (NEW.action='user_role_assigned')
              EXECUTE FUNCTION public.rh023_fixture_reject_audit();
        """)
    assert client.post(f"{ADMIN}/users/{api.user}/roles", headers=headers,
                       json={"role": "auditor", "assigned": True}).status_code == 422
    with api.db.connect() as db:
        assert not db.scalar(text("""
            SELECT EXISTS (SELECT FROM user_roles ur JOIN roles r ON r.id=ur.role_id
                    WHERE ur.user_id=:id AND r.code='auditor')
        """), {"id": api.user})
        assert db.scalar(text("SELECT count(*) FROM audit_logs WHERE action='user_role_assigned'")) == 0


def test_administration_rejects_work_dependency_loss(administration):
    api, client, _, headers = administration
    with api.db.connect() as db:
        protected = db.scalar(text("""
            SELECT m.user_id FROM project_members m JOIN projects p ON p.id=m.project_id
            WHERE m.member_role='leader' AND m.ended_at IS NULL AND p.status IN ('planning','active')
            ORDER BY m.user_id LIMIT 1
        """))
    assert protected is not None
    assert client.post(f"{ADMIN}/users/{protected}/roles", headers=headers,
                       json={"role": "student", "assigned": False}).status_code == 409
    assert client.patch(f"{ADMIN}/users/{protected}/status", headers=headers,
                        json={"expected_active": True, "is_active": False}).status_code == 409


def test_administration_audit_history_blocks_lossy_downgrade(administration):
    api, client, _, headers = administration
    result = client.post(f"{ADMIN}/users/{api.user}/roles", headers=headers,
                         json={"role": "auditor", "assigned": True})
    assert result.status_code == 200
    with api.db.connect() as db, pytest.raises(DBAPIError, match="audit history requires the forward schema"):
        migrate(db, "0031_observatory_revision_read", downgrade=True)
    with api.db.connect() as db:
        assert db.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == HEAD
        assert db.scalar(text("SELECT count(*) FROM audit_logs WHERE action='user_role_assigned'")) == 1


def test_own_password_concurrent_compare_and_swap(administration):
    from secrets import token_urlsafe
    from app.auth.passwords import hash_password
    from app.db.session import build_engine

    api, _, _, _ = administration
    with api.db.connect() as db:
        expected = db.scalar(text("SELECT password_hash FROM users WHERE id=:id"), {"id": api.user})
    replacements = [hash_password(token_urlsafe(24)) for _ in range(2)]
    engine = build_engine(api.settings.model_copy(update={"postgres_pool_size": 2}))
    barrier = Barrier(2)

    def attempt(replacement):
        try:
            with engine.begin() as db:
                bind_actor(db, api.user)
                barrier.wait(timeout=5)
                db.execute(text("CALL public.sp_change_own_password(:previous,:replacement)"),
                           {"previous": expected, "replacement": replacement})
            return "committed"
        except DBAPIError as error:
            return error.orig.sqlstate

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(attempt, replacements))
        assert sorted(statuses) == ["P2001", "committed"]
    finally:
        engine.dispose()
    with api.db.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM audit_logs WHERE action='password_changed'")) == 1
