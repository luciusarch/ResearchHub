"""Tests for the catalog and archive over the restricted application connection."""

import json

import pytest
from sqlalchemy import text

from app.benchmark.dataset import migrate
from app.api.product.observatory_catalog import HEAD
from app.api.product.observatory_evidence import read_archive, sanitize_plan
from authentication.test_http import bearer
from procedures.fixtures import account_with_role

URL = "/api/v1/observatory"
CASE = "cloud-small-balanced-q07-application"


@pytest.fixture
def observatory_api(auth_api):
    with auth_api.db.connect() as db:
        migrate(db, HEAD)
    auth_api.client()
    return auth_api


def admin(auth_api):
    with auth_api.db.connect() as db:
        user = account_with_role(db, "admin")
    return user, bearer(auth_api.app.state.tokens.issue(user))


def test_observatory_catalog_matches_live_metadata(observatory_api):
    auth_api = observatory_api
    _, headers = admin(auth_api)
    response = auth_api.client().get(URL + "/catalog", headers=headers)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    overview = data["overview"]
    with auth_api.db.connect() as db:
        assert overview["postgres"] == db.exec_driver_sql("SHOW server_version").scalar_one()
        assert overview["revision"] == db.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == HEAD
        counts = db.execute(text("""
            SELECT count(*) AS tables, count(*) FILTER (WHERE relforcerowsecurity) AS force_rls_tables
            FROM pg_catalog.pg_class
            WHERE relnamespace='public'::regnamespace AND relkind='r' AND relname <> 'alembic_version'
        """)).mappings().one()
        assert all(overview[key] == value for key, value in counts.items())
        fk = db.exec_driver_sql("""
            SELECT count(*) FROM pg_catalog.pg_constraint WHERE connamespace='public'::regnamespace AND contype='f'
        """).scalar_one()
        assert overview["foreign_keys"] == fk
    assert overview["at_head"]
    assert sum(not c["nullable"] for t in data["tables"] for c in t["columns"]) == overview["not_null"]
    assert any(len(row["columns"]) > 1 and len(row["columns"]) == len(row["target_columns"])
               for row in data["constraints"] if row["kind"] == "FOREIGN KEY")
    assert {row["kind"] for row in data["objects"]} == {"view", "procedure", "function"}
    assert {row["name"] for row in data["security"]["roles"] if row["login"]} == {"rh_app", "rh_credential_reader"}
    assert {"rh_private", "definition", "predicate", "prosrc", "polqual", "default"}.isdisjoint(
        response.text.replace('"', ' ').replace(':', ' ').split()
    )
    print(f"RH022_CATALOG {json.dumps(overview, sort_keys=True)}")


@pytest.mark.parametrize("path", ["/catalog", "/benchmarks", "/plans/" + CASE])
def test_observatory_auth_required_per_resource(auth_api, path):
    client = auth_api.client()
    assert client.get(URL + path).status_code == 401
    student = bearer(auth_api.app.state.tokens.issue(auth_api.user))
    assert client.get(URL + path, headers=student).status_code == 403
    assert client.post(URL + path, headers=student).status_code == 405


def report_archive_error(response, test):
    if response.status_code != 200:
        code = "unexpected_response"
        if response.status_code == 503 and response.json().get("code") == "evidence_unavailable":
            code = "evidence_unavailable"
        print(f"RH022_HTTP test={test} status={response.status_code} code={code}")


def test_observatory_role_revocation_applies_to_existing_token(observatory_api):
    auth_api = observatory_api
    actor, headers = admin(auth_api)
    client = auth_api.client()
    response = client.get(URL + "/benchmarks", headers=headers)
    report_archive_error(response, "role_revocation")
    assert response.status_code == 200
    with auth_api.db.begin() as db:
        db.execute(text("""
            DELETE FROM public.user_roles WHERE user_id=:actor AND role_id=(SELECT id FROM public.roles WHERE code='admin')
        """), {"actor": actor})
    assert client.get(URL + "/catalog", headers=headers).status_code == 403
    assert client.get(URL + "/plans/" + CASE, headers=headers).status_code == 403
    with auth_api.db.begin() as db:
        db.execute(text("UPDATE public.users SET is_active=false WHERE id=:actor"), {"actor": actor})
    assert client.get(URL + "/benchmarks", headers=headers).status_code == 401


def test_observatory_archive_context_pagination_and_invalid_filters(observatory_api):
    auth_api = observatory_api
    _, headers = admin(auth_api)
    client = auth_api.client()

    def get(path):
        return client.get(URL + path, headers=headers)

    comparison = "/benchmarks?scale=small&distribution=balanced&workload=Q07&configuration=application"
    response = get(comparison)
    report_archive_error(response, "archive_context")
    assert response.status_code == 200
    cloud = response.json()["items"][0]
    windows = get(comparison + "&environment=windows").json()["items"][0]
    assert (cloud["baseline_ms"], cloud["median_ms"]) == (0.177, 0.183)
    assert cloud["reduction_percent"] < 0
    assert cloud["speedup"] == pytest.approx(0.177 / 0.183)
    assert windows["environment"] == "windows" and windows["median_ms"] != cloud["median_ms"]
    plan = get("/plans/" + cloud["scenario_key"])
    assert plan.status_code == 200 and plan.json()["case"] == cloud
    assert plan.headers["cache-control"] == "no-store"
    assert get("/plans/nonexistent-case-000").status_code == 404
    assert get("/benchmarks?limit=1").json()["next_offset"] == 1
    assert get("/benchmarks?limit=1&offset=1").json()["items"] != get("/benchmarks?limit=1").json()["items"]
    for suffix in ("/benchmarks?sql=SELECT", "/catalog?schema=pg_catalog", "/plans/" + CASE + "?sql=SELECT",
                   "/benchmarks?environment=local", "/benchmarks?limit=101", "/benchmarks?offset=-1"):
        assert get(suffix).status_code == 422, suffix
    print(f"RH022_BENCH cloud={cloud['median_ms']} windows={windows['median_ms']} negative=true equivalence=true")


def test_observatory_minimal_revision_privileges(observatory_api):
    auth_api = observatory_api
    with auth_api.db.connect() as db:
        granted = db.exec_driver_sql("""
            SELECT has_column_privilege('rh_app','public.alembic_version','version_num','SELECT'),
                   has_table_privilege('rh_app','public.alembic_version','SELECT,INSERT,UPDATE,DELETE,TRUNCATE'),
                   has_column_privilege('rh_credential_reader','public.alembic_version','version_num','SELECT'),
                   has_column_privilege('rh_app','public.alembic_version','version_num','SELECT WITH GRANT OPTION')
        """).one()
        assert tuple(granted) == (True, False, False, False)


def test_observatory_plan_recursively_excludes_expressions():
    node = {"Node Type": "Seq Scan", "children": [], "Relation Name": "tasks", "Filter": "private"}
    root = {"Node Type": "Aggregate", "children": [node], "Query Text": "private"}
    result = sanitize_plan(root, {"tasks"}, set()).model_dump_json()
    assert "private" not in result
    assert '"relation":"tasks"' in result


@pytest.mark.parametrize("bad", [
    {"Node Type": "ey-secret"},
    {"Relation Name": "private name"},
    {"Index Name": []},
    {"Actual Rows": "123"},
    {"Actual Rows": float("inf")},
    {"Plan Rows": -1},
    {"children": [{}] * 81},
])
def test_observatory_rejects_invalid_plan_values(bad):
    with pytest.raises(ValueError):
        sanitize_plan({"Node Type": "Seq Scan", "children": [], **bad}, {"tasks"}, set())


def test_observatory_invalid_archive_unavailable(observatory_api, tmp_path, monkeypatch):
    auth_api = observatory_api
    from app.api.product import observatory_evidence

    path = tmp_path / "archive.json"
    monkeypatch.setattr(observatory_evidence, "DATA", path)
    read_archive.cache_clear()
    _, headers = admin(auth_api)
    client = auth_api.client()
    for content in (None, b"{}", b" " * 4_000_001):
        if content is not None:
            path.write_bytes(content)
        result = client.get(URL + "/benchmarks", headers=headers)
        assert result.status_code == 503 and result.json()["code"] == "evidence_unavailable"
    read_archive.cache_clear()


def test_observatory_modified_valid_archive_rejected(observatory_api, tmp_path, monkeypatch):
    from app.api.product import observatory_evidence

    payload = observatory_evidence.DATA.read_bytes()
    path = tmp_path / "modified.json"
    path.write_bytes(payload + b" ")
    assert json.loads(path.read_bytes()) == json.loads(payload)
    monkeypatch.setattr(observatory_evidence, "DATA", path)
    read_archive.cache_clear()
    try:
        _, headers = admin(observatory_api)
        result = observatory_api.client().get(URL + "/benchmarks", headers=headers)
        assert result.status_code == 503 and result.json()["code"] == "evidence_unavailable"
    finally:
        read_archive.cache_clear()


def test_observatory_revision_acl_roundtrip(observatory_api):
    with observatory_api.db.connect() as db:
        before = db.exec_driver_sql("SELECT count(*) FROM public.projects").scalar_one()
        db.commit()
        assert db.engine.url.database.startswith("researchhub_seed_rh012_")
        migrate(db, "0030_library_runtime_contract", downgrade=True)
        assert db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == "0030_library_runtime_contract"
        assert not db.exec_driver_sql("""
            SELECT has_column_privilege('rh_app','public.alembic_version','version_num','SELECT')
        """).scalar_one()
        db.commit()
        migrate(db, HEAD)
        assert db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == HEAD
        assert db.exec_driver_sql("SELECT count(*) FROM public.projects").scalar_one() == before
        assert db.exec_driver_sql("""
            SELECT has_column_privilege('rh_app','public.alembic_version','version_num','SELECT')
        """).scalar_one()
