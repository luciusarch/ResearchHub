from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.api.product import library
from app.benchmark.dataset import migrate
from integrity.fixtures import add_member, add_project, add_user, execute
from .test_work import headers


@pytest.fixture
def library_http(auth_api):
    api = auth_api
    with api.db.connect() as db:
        migrate(db, "head")
    with api.db.begin() as db:
        member = add_user(db, "l3-library-member@example.invalid")
        project = add_project(db, api.user, state="active")
        other = add_project(db, api.user, state="active")
        add_member(db, project, member)
        db.exec_driver_sql("ALTER TABLE public.research_resources ALTER COLUMN id RESTART WITH 9007199254740993")
    return SimpleNamespace(api=api, client=api.client(), leader=headers(api, api.user),
                           member=headers(api, member), project=f"/api/v1/projects/{project}",
                           other=f"/api/v1/projects/{other}")


CREATE = {"title": "Synthetic library resource", "doi": " 10.1234/HTTP Fixture ", "notes": "Synthetic note"}
EDIT = {"expected_version": "1", "title": "Updated fixture", "url": "https://example.invalid/document"}


def test_versioned_library_reads_and_native_resource_commands(library_http):
    fx = library_http
    create = fx.client.post(fx.project + "/resources", headers=fx.leader, json=CREATE)
    assert create.status_code == 201, create.text
    assert create.json() == {"resource_id": "9007199254740993", "edit_version": "1"}
    resource = create.json()["resource_id"]
    path = f"{fx.project}/resources/{resource}"
    duplicate = fx.client.post(fx.project + "/resources", headers=fx.leader,
                               json=CREATE | {"doi": "10.1234/http fixture"})
    assert duplicate.status_code == 409 and "23505" not in duplicate.text and "10.1234" not in duplicate.text
    assert fx.client.post(fx.other + "/resources", headers=fx.leader, json=CREATE).status_code == 201
    assert fx.client.patch(path, headers=fx.member, json=EDIT).status_code == 403
    assert fx.client.patch(f"{fx.other}/resources/{resource}", headers=fx.leader, json=EDIT).status_code == 403
    actual = fx.client.patch(path, headers=fx.leader, json=EDIT)
    assert actual.status_code == 200 and actual.json() == {"edit_version": "2"}
    stale = fx.client.patch(path, headers=fx.leader, json=EDIT)
    assert stale.status_code == 409 and "rh020_stale" not in stale.text
    for auth, capability in ((fx.leader, True), (fx.member, False)):
        page = fx.client.get(fx.project + "/library-resources", params={"q": "HTTP fixture", "limit": 1}, headers=auth)
        assert page.status_code == 200
        assert page.json() == {
            "items": [{"id": resource, "title": EDIT["title"], "doi": CREATE["doi"],
                       "url": EDIT["url"], "notes": None, "edit_version": "2"}],
            "has_more": False, "next_offset": None, "next_cursor": None, "can_write": capability,
        }
    previous = fx.client.get(fx.project + "/resources", headers=fx.member).json()
    assert "edit_version" not in previous["items"][0] and "can_write" not in previous
    assert fx.client.get(fx.other + "/library-resources", headers=fx.member).status_code == 404
    with fx.api.db.connect() as db:
        events = execute(db, """
            SELECT action, new_data FROM public.audit_logs WHERE entity_id=:id ORDER BY id
        """, id=int(resource)).all()
        project = int(fx.project.rsplit("/", 1)[-1])
        assert events == [
            ("research_resource_created", {"project_id": project, "edit_version": 1}),
            ("research_resource_edited", {"project_id": project, "edit_version": 2}),
        ]
    print("RH020_L31 library native_create=201 native_edit=200 duplicate=409 stale=409 scoped_read=404 exact_id=true")


def test_library_inputs_and_body_limits(library_http):
    fx = library_http
    post = fx.project + "/resources"
    for extra in ("created_by", "actor_id", "resource_id", "project_id"):
        assert fx.client.post(post, headers=fx.leader, json=CREATE | {extra: "1"}).status_code == 422
    assert fx.client.post(post, headers=fx.leader, json=CREATE | {"url": "javascript:fixture"}).status_code == 400
    assert fx.client.post(post, headers=fx.leader, json={"title": "no locator"}).status_code == 400
    assert fx.client.post(post, headers=fx.leader, json=CREATE | {"title": "x" * 301}).status_code == 422
    create = fx.client.post(post, headers=fx.leader, json={"title": "URL only", "url": "https://example.invalid"})
    path = f"{post}/{create.json()['resource_id']}"
    for invalid in (1, True, "01", "9223372036854775808"):
        assert fx.client.patch(path, headers=fx.leader, json=EDIT | {"expected_version": invalid}).status_code == 422
    assert fx.client.patch(path, headers=fx.leader, json=EDIT | {"doi": CREATE["doi"]}).status_code == 422
    for method, route in (("POST", post), ("PATCH", path)):
        assert fx.client.request(method, route, headers=fx.leader, content=b" " * 65537).status_code == 413
    with fx.api.db.connect() as db:
        assert db.exec_driver_sql("SELECT count(*) FROM public.audit_logs").scalar_one() == 1


@pytest.mark.parametrize("failure, status", [("audit", 422), ("response", 500)])
def test_library_mutation_rollback(library_http, monkeypatch, failure, status):
    fx = library_http
    if failure == "audit":
        with fx.api.db.begin() as db:
            db.exec_driver_sql("""
                CREATE FUNCTION public.fixture_bad_resource_audit() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN NEW.new_data := NEW.new_data || '{"fixture":true}'; RETURN NEW; END
                $$;
                CREATE TRIGGER fixture_bad_resource_audit BEFORE INSERT ON public.audit_logs
                FOR EACH ROW EXECUTE FUNCTION public.fixture_bad_resource_audit()
            """)
    else:
        class InvalidResourceResult(BaseModel):
            absent: str
        monkeypatch.setattr(library, "ResourceCreated", InvalidResourceResult)
    response = fx.client.post(fx.project + "/resources", headers=fx.leader, json=CREATE)
    assert response.status_code == status and "fixture" not in response.text
    with fx.api.db.connect() as db:
        assert execute(db, "SELECT count(*) FROM public.research_resources WHERE doi=:doi",
                       doi=CREATE["doi"]).scalar_one() == 0
        assert db.exec_driver_sql("SELECT count(*) FROM public.audit_logs").scalar_one() == 0
    print(f"RH020_L31 rollback={failure} http={status} resource_delta=0 audit_delta=0")
