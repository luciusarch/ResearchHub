from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.api.product import mentor
from app.benchmark.dataset import migrate
from integrity.fixtures import add_advisor, add_member, add_project, add_user, execute
from .test_work import headers


START = {"scheduled_at": "2090-01-01T13:00:00+03:00"}
NEXT = {"scheduled_at": "2090-02-01T07:00:00-05:00", "expected_version": "1"}
FEEDBACK = "Synthetic completed feedback"


@pytest.fixture
def mentor_http(auth_api):
    api = auth_api
    with api.db.connect() as db:
        migrate(db, "head")
    with api.db.begin() as db:
        advisor = add_user(db, "l3-advisor@example.invalid")
        outsider = add_user(db, "l3-outside-advisor@example.invalid")
        execute(db, """
            INSERT INTO public.user_roles (user_id,role_id)
            SELECT a.user_id,r.id FROM public.roles AS r CROSS JOIN (VALUES (:advisor),(:outsider)) AS a(user_id)
            WHERE r.code='advisor'
        """, advisor=advisor, outsider=outsider)
        project = add_project(db, api.user)
        outside = add_project(db, api.user)
        add_advisor(db, project, advisor)
        # Even a global advisor with a legitimate assignment cannot act in another project.
        add_advisor(db, outside, outsider)
        db.exec_driver_sql("ALTER TABLE public.mentor_sessions ALTER COLUMN id RESTART WITH 9007199254740993")
    return SimpleNamespace(api=api, client=api.client(), advisor=headers(api, advisor),
                           outsider=headers(api, outsider), member=headers(api, api.user),
                           project=project, advisor_id=advisor, root=f"/api/v1/projects/{project}")


def schedule(fx):
    response = fx.client.post(fx.root + "/mentor-sessions", headers=fx.advisor, json=START)
    assert response.status_code == 201, response.text
    assert response.json()["session_version"] == "1"
    return response.json()["session_id"]


def test_mentor_commands_workload_and_project_feedback(mentor_http):
    fx = mentor_http
    client = fx.client
    assigned = client.get("/api/v1/mentor/assigned-projects", headers=fx.advisor).json()
    assert [p["project_id"] for p in assigned["items"]] == [str(fx.project)]
    assert assigned["items"][0]["status"] == "planning"
    assert client.get("/api/v1/mentor/assigned-projects", headers=fx.member).json()["items"] == []
    first, second = schedule(fx), schedule(fx)
    assert first == "9007199254740993"
    first_path, second_path = (f"{fx.root}/mentor-sessions/{session}" for session in (first, second))
    assert client.patch(first_path + "/reschedule", headers=fx.advisor, json=NEXT).json() == {"session_version": "2"}
    assert client.patch(first_path + "/reschedule", headers=fx.advisor, json=NEXT).status_code == 409
    assert client.post(first_path + "/complete", headers=fx.outsider, json={"expected_version": "2"}).status_code == 403

    feedback_path = fx.root + "/mentor-feedback"
    assert client.get(feedback_path, headers=fx.member).json()["items"] == []
    assert client.post(first_path + "/complete", headers=fx.advisor,
                       json={"expected_version": "2", "feedback": FEEDBACK}).json() == {"session_version": "3"}
    assert client.post(second_path + "/cancel", headers=fx.advisor,
                       json={"expected_version": "1"}).json() == {"session_version": "2"}
    terminal = client.patch(first_path + "/reschedule", headers=fx.advisor, json=NEXT | {"expected_version": "3"})
    assert terminal.status_code == 409 and "ri_mentor" not in terminal.text
    assert client.get(feedback_path, headers=fx.outsider).status_code == 404
    page = client.get(feedback_path, headers=fx.member).json()
    assert page["items"] == [{"session_id": first, "scheduled_at": "2090-02-01T12:00:00Z", "feedback": FEEDBACK}]
    managed = "/api/v1/mentor/managed-sessions"
    all_sessions = client.get(managed, headers=fx.advisor, params={"limit": 1}).json()
    assert all_sessions["has_more"] and all_sessions["items"][0]["id"] == second
    assert all_sessions["items"][0]["session_version"] == "2"
    assert client.get(managed, headers=fx.advisor, params={"window": "upcoming"}).json()["items"] == []
    old = client.get("/api/v1/mentor/sessions", headers=fx.advisor).json()["items"]
    assert len(old) == 2 and all("session_version" not in item for item in old)
    workload = client.get("/api/v1/mentor/workload", headers=fx.advisor).json()["items"]
    assert workload == [{"advisor_id": str(fx.advisor_id), "active_project_count": 1, "upcoming_session_count": 0}]
    with fx.api.db.begin() as db:
        audit = db.exec_driver_sql("SELECT action,new_data FROM public.audit_logs ORDER BY id").all()
        assert audit == [
            (f"mentor_session_{action}", {"project_id": fx.project, "status": status, "session_version": version})
            for action, status, version in (
                ("scheduled", "scheduled", 1), ("scheduled", "scheduled", 1), ("rescheduled", "scheduled", 2),
                ("completed", "completed", 3), ("cancelled", "cancelled", 2),
            )
        ]
        execute(db, """
            UPDATE public.project_advisors SET ended_at=clock_timestamp()
            WHERE project_id=:project AND advisor_id=:advisor
        """, project=fx.project, advisor=fx.advisor_id)
    assert client.get("/api/v1/mentor/assigned-projects", headers=fx.advisor).json()["items"] == []
    assert client.get(managed, headers=fx.advisor).json()["items"] == []
    assert client.get(feedback_path, headers=fx.advisor).status_code == 404
    assert client.post(fx.root + "/mentor-sessions", headers=fx.advisor, json=START).status_code == 403
    print("RH020_L32 schedule=201 reschedule=200 complete=200 cancel=200 stale=409 terminal=409 revoked=true audit=5")


def test_mentor_rejects_forged_fields_dates_and_oversized_bodies(mentor_http):
    fx = mentor_http
    root = fx.root + "/mentor-sessions"
    assert fx.client.post(root, headers=fx.member, json=START).status_code == 403
    assert fx.client.post(root, headers=fx.outsider, json=START).status_code == 403
    for invalid in ("infinity", "2090-01-01T12:00:00", "2090-02-30T12:00:00Z", 12345):
        assert fx.client.post(root, headers=fx.advisor, json={"scheduled_at": invalid}).status_code == 422
    for extra in ("advisor_id", "actor_id", "project_id", "status", "session_id"):
        assert fx.client.post(root, headers=fx.advisor, json=START | {extra: "1"}).status_code == 422
    session = schedule(fx)
    path = f"{root}/{session}"
    for method, target in (("POST", root), ("PATCH", path+"/reschedule"), ("POST", path+"/complete"), ("POST", path+"/cancel")):
        assert fx.client.request(method, target, headers=fx.advisor, content=b" " * 65537).status_code == 413
    for body in ({"expected_version": 1}, {"expected_version": "9223372036854775808"},
                 {"expected_version": "1", "feedback": "x" * 4001}, {"expected_version": "1", "advisor_id": "42"}):
        assert fx.client.post(path + "/complete", headers=fx.advisor, json=body).status_code == 422
    with fx.api.db.connect() as db:
        assert db.exec_driver_sql("SELECT count(*) FROM public.audit_logs").scalar_one() == 1


def test_project_feedback_hides_legacy_drafts_and_cancelled_content(mentor_http):
    fx = mentor_http
    with fx.api.db.begin() as db:
        cancelled = execute(db, """
            INSERT INTO public.mentor_sessions (project_id,advisor_id,scheduled_at,status,feedback)
            SELECT :project,:advisor,CAST(:at AS timestamptz),'scheduled',:feedback
            FROM generate_series(1,2) RETURNING id
        """, project=fx.project, advisor=fx.advisor_id, at=START["scheduled_at"],
            feedback="Synthetic legacy draft").scalars().first()
        execute(db, "UPDATE public.mentor_sessions SET status='cancelled' WHERE id=:id", id=cancelled)
    projection = fx.client.get(fx.root + "/mentor-feedback", headers=fx.member)
    assert projection.status_code == 200 and projection.json()["items"] == []
    own = fx.client.get("/api/v1/mentor/sessions", headers=fx.advisor).json()["items"]
    assert {item["status"] for item in own} == {"scheduled", "cancelled"}
    assert {item["feedback"] for item in own} == {"Synthetic legacy draft"}


def test_current_project_membership_cannot_replace_revoked_advisor_role(mentor_http):
    fx = mentor_http
    with fx.api.db.begin() as db:
        add_member(db, fx.project, fx.advisor_id)
        execute(db, "DELETE FROM public.user_roles WHERE user_id=:advisor", advisor=fx.advisor_id)
    assert fx.client.get(fx.root, headers=fx.advisor).status_code == 200
    assert fx.client.get("/api/v1/mentor/assigned-projects", headers=fx.advisor).json()["items"] == []
    assert fx.client.post(fx.root + "/mentor-sessions", headers=fx.advisor, json=START).status_code == 403


@pytest.mark.parametrize("failure, status", [("audit", 422), ("response", 500)])
def test_completion_rolls_back_audit_and_feedback(mentor_http, monkeypatch, failure, status):
    fx = mentor_http
    session = schedule(fx)
    if failure == "audit":
        with fx.api.db.begin() as db:
            db.exec_driver_sql("""
                CREATE FUNCTION public.fixture_bad_mentor_audit() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN NEW.new_data := NEW.new_data || '{"fixture":true}'; RETURN NEW; END
                $$;
                CREATE TRIGGER fixture_bad_mentor_audit BEFORE INSERT ON public.audit_logs
                FOR EACH ROW EXECUTE FUNCTION public.fixture_bad_mentor_audit()
            """)
    else:
        class InvalidMentorResult(BaseModel):
            absent: str
        monkeypatch.setattr(mentor, "MentorChanged", InvalidMentorResult)
    result = fx.client.post(f"{fx.root}/mentor-sessions/{session}/complete", headers=fx.advisor,
                            json={"expected_version": "1", "feedback": FEEDBACK})
    assert result.status_code == status and FEEDBACK not in result.text
    with fx.api.db.connect() as db:
        assert execute(db, """
            SELECT status,feedback,session_version FROM public.mentor_sessions WHERE id=:id
        """, id=int(session)).one() == ("scheduled", None, 1)
        assert db.exec_driver_sql("SELECT count(*) FROM public.audit_logs").scalar_one() == 1
    print(f"RH020_L32 rollback={failure} http={status} session_version=1 audit_delta=0")
