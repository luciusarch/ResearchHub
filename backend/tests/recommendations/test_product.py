from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.auth.runtime import RuntimeIdentityError, initialize
from app.benchmark.dataset import migrate
from app.core.config import Settings
from app.main import create_app
from integrity.fixtures import LATER, add_member, add_project, execute
from .test_consent import events, rejects
from .conftest import actor
from .test_scoring import linked_project, proficiency, required_skills, score

PROFILE = "/api/v1/team-builder/profile"
PREFERENCES = "/api/v1/team-builder/preferences"
CONSENT = "/api/v1/team-builder/consent"
WITHDRAWAL = "/api/v1/team-builder/withdrawal"


@pytest.fixture
def runtime_settings(recommendation_db, disposable_login_passwords):
    return Settings(
        postgres_db=recommendation_db.owner.url.database,
        postgres_user="rh_app",
        postgres_password=SecretStr(disposable_login_passwords["rh_app"]),
        auth_credentials_password=SecretStr(disposable_login_passwords["rh_credential_reader"]),
        auth_signing_key=SecretStr(token_urlsafe(32)),
        auth_enabled=True,
        postgres_pool_size=1,
        postgres_max_overflow=0,
    )


@pytest.fixture
def api(recommendation_db, runtime_settings):
    db = recommendation_db
    with db.owner.connect() as connection:
        migrate(connection, "0025_team_builder_reads")
    app = create_app(runtime_settings)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, db, lambda user: {"Authorization": "Bearer " + app.state.tokens.issue(user)}


def rankings(project):
    return f"/api/v1/projects/{project}/recommendations"


def test_explicit_version_idempotency_preferences_and_atomic_history(api):
    client, db, headers = api
    candidate = db.people.candidate
    actor = headers(candidate)
    initial = client.get(PROFILE, headers=actor)
    assert initial.status_code == 200
    assert initial.headers["cache-control"] == "private, no-store"
    assert initial.json() == {
        "current_consent_version": 1, "consent_version": None, "consent_granted_at": None,
        "consent_withdrawn_at": None, "participating": False, "availability_hours": "8",
        "interest_category": "Computing", "experience_count": 3,
    }
    saved = client.patch(PREFERENCES, json={
        "availability_hours": "6.125", "interest_category": "Computing", "experience_count": None,
    }, headers=actor)
    assert saved.status_code == 200 and saved.json()["participating"] is False
    assert saved.json()["availability_hours"] == "6.125"
    assert client.post(CONSENT, json={"version": 2}, headers=actor).status_code == 400
    accepted = client.post(CONSENT, json={"version": 1}, headers=actor)
    assert accepted.status_code == 200 and accepted.json()["changed"]
    assert accepted.json()["profile"]["participating"]
    assert client.post(CONSENT, json={"version": 1}, headers=actor).json()["changed"] is False
    assert client.post(WITHDRAWAL, json={}, headers=actor).json()["profile"]["participating"] is False
    assert client.post(WITHDRAWAL, json={}, headers=actor).json()["changed"] is False
    assert client.post(CONSENT, json={"version": 1}, headers=actor).json()["changed"]
    with db.owner.connect() as connection:
        assert [row.event_kind for row in events(connection, candidate)] == ["granted", "withdrawn", "granted"]
    print("RH019_HTTP_CONSENT opt_in=explicit version=1 preference_only=false duplicate=no_change transitions=3")


def test_rank_and_direct_compatibility_share_only_authorized_projection(api):
    client, db, headers = api
    p = db.people
    with db.owner.begin() as connection:
        project, coordinator = linked_project(connection, p)
        for skill in required_skills(connection, project, (2, 1, 1)):
            proficiency(connection, p.candidate, skill, 3)
            proficiency(connection, p.other, skill, 3)
        add_member(connection, project, p.outsider)
    lead = headers(p.leader)
    other_actor = headers(p.other)
    target = rankings(project)
    assert client.get(target, headers=lead).json() == {"items": []}
    assert client.patch(PREFERENCES, json={
        "availability_hours": "8", "interest_category": "Computing", "experience_count": 3,
    }, headers=other_actor).status_code == 200
    assert client.post(CONSENT, json={"version": 1}, headers=headers(p.candidate)).status_code == 200
    response = client.get(target, headers=lead)
    assert response.status_code == 200 and response.headers["cache-control"] == "private, no-store"
    item, = response.json()["items"]
    assert item["user_id"] == str(p.candidate) and item["total_score"] == "78.25"
    assert item["display_name"] == "Fixture"
    assert set(item) == {"user_id", "display_name", "total_score", "explanation"}
    assert item["explanation"] == {
        "coverage_score": "41.25", "availability_score": "16.00", "interest_score": "15.00",
        "experience_score": "6.00", "total_gap": "4", "covered_slots": "3",
        "matched_skills": [
            {"skill_id": str(n), "skill_label": f"Skill {n}", "gap": gap}
            for n, gap in enumerate((2, 1, 1), start=1)
        ],
    }
    assert client.get(f"{target}/{p.candidate}", headers=lead).json() == item
    denied = client.get(rankings(999999), headers=lead)
    for user in (p.outsider, p.admin, p.advisor, p.other, coordinator):
        result = client.get(target, headers=headers(user))
        assert result.status_code == 404 and result.json() == denied.json()
        assert client.get(f"{target}/{p.candidate}", headers=headers(user)).json() == denied.json()
    assert client.get(f"{target}/{p.other}", headers=lead).json() == denied.json()
    for limit in (0, 51, -1):
        assert client.get(target, headers=lead, params={"limit": limit}).status_code == 422
    assert client.post(WITHDRAWAL, json={}, headers=headers(p.candidate)).status_code == 200
    assert client.get(target, headers=lead).json() == {"items": []}
    assert client.get(f"{target}/{p.candidate}", headers=lead).status_code == 404
    print("RH019_HTTP_RANK exact=78.25 direct=identical unauthorized=404 hidden=404 withdrawn=empty fields=minimum")


def test_profile_is_self_only_and_inactive_or_nonstudent_are_denied(api):
    client, db, headers = api
    target = rankings(db.people.project)
    assert client.get(PROFILE).status_code == 401 and client.get(target).status_code == 401
    assert client.get(PROFILE, headers=headers(db.people.admin)).status_code == 403
    assert client.get(PROFILE, headers=headers(db.people.inactive)).status_code == 401
    actor = headers(db.people.other)
    assert client.get(PROFILE, headers=actor).json()["availability_hours"] is None
    assert client.post(CONSENT, json={"version": 1, "user_id": str(db.people.candidate)}, headers=actor).status_code == 422
    assert client.post(WITHDRAWAL, json={"user_id": str(db.people.candidate)}, headers=actor).status_code == 422
    assert client.patch(PREFERENCES, json={"availability_hours": 5, "interest_category": None,
                                           "experience_count": None}, headers=actor).status_code == 422
    assert client.get(PROFILE, headers=headers(db.people.candidate)).json()["availability_hours"] == "8"
    with db.reader.begin() as connection:
        rejects(connection, "SELECT * FROM rh_team.get_recommendation_profile()")
        rejects(connection, "SELECT rh_team.recommendation_candidate_name(1,1)")
    print("RH019_HTTP_PRIVACY own_only=true unauthenticated=401 nonstudent=403 forged_subject=422 reader=42501")


def test_product_reads_downgrade_without_removing_consent_or_scoring(api):
    client, db, headers = api
    target = rankings(db.people.project)
    assert client.post(CONSENT, json={"version": 1}, headers=headers(db.people.candidate)).status_code == 200
    with db.owner.connect() as connection:
        migrate(connection, "0024_recommendation_scoring", downgrade=True)
        assert connection.exec_driver_sql("SELECT to_regprocedure('rh_team.get_recommendation_profile()')").scalar_one() is None
        assert [row.event_kind for row in events(connection, db.people.candidate)] == ["granted"]
        connection.rollback()
        migrate(connection, "0025_team_builder_reads")
    assert client.get(target, headers=headers(db.people.leader)).json()["items"][0]["user_id"] == str(db.people.candidate)
    with db.owner.begin() as connection:
        full = add_project(connection, db.people.leader, capacity=1, state="active")
        execute(connection, "UPDATE public.projects SET status='completed' WHERE id=:id", id=db.people.project)
    for project in (db.people.project, full):
        assert client.get(rankings(project), headers=headers(db.people.leader)).status_code == 404
    print("RH019_HTTP_MIGRATION scoring_retained=true consent_retained=true completed=404 full=404")


def test_context_is_project_scoped_and_independent_of_eligible_candidates(api):
    client, db, headers = api
    p = db.people
    with db.owner.connect() as connection:
        migrate(connection, "0026_team_builder_context")
    with db.owner.begin() as connection:
        linked, coordinator = linked_project(connection, p, limit=6)
        skill, = required_skills(connection, linked, (2,))
        add_member(connection, linked, p.outsider)
        proficiency(connection, p.leader, skill, 3)
        proficiency(connection, p.outsider, skill, 2)
        proficiency(connection, p.candidate, skill, 4)
        full = add_project(connection, p.leader, capacity=1, state="active")
        inactive = add_project(connection, p.leader, capacity=5, state="planning")

    def context(project):
        return f"/api/v1/projects/{project}/recommendation-context"

    lead = headers(p.leader)
    assert client.get(rankings(linked), headers=lead).json() == {"items": []}
    response = client.get(context(linked), headers=lead)
    assert response.status_code == 200 and response.headers["cache-control"] == "private, no-store"
    assert response.json() == {
        "project_id": str(linked), "capacity": 6, "active_members": 2, "remaining_capacity": 4,
        "total_gap": "1",
        "required_skills": [{
            "skill_id": str(skill), "skill_label": "Skill 1", "required_proficiency": 3,
            "required_members": 2, "qualified_active_members": "1", "gap": 1,
        }],
    }
    independent = client.get(context(p.project), headers=lead).json()
    assert independent == {
        "project_id": str(p.project), "capacity": 4, "active_members": 1, "remaining_capacity": 3,
        "total_gap": "0", "required_skills": [],
    }
    assert client.post(CONSENT, json={"version": 1}, headers=headers(p.candidate)).status_code == 200
    ranked, = client.get(rankings(linked), headers=lead).json()["items"]
    assert ranked["explanation"]["total_gap"] == response.json()["total_gap"]
    assert ranked["explanation"]["matched_skills"][0]["gap"] == response.json()["required_skills"][0]["gap"]

    assert client.get(context(linked)).status_code == 401
    missing = client.get(context(999999), headers=lead)
    for project, actor in ((linked, p.outsider), (linked, p.admin), (linked, coordinator),
                           (full, p.leader), (inactive, p.leader)):
        denied = client.get(context(project), headers=headers(actor))
        assert denied.status_code == 404 and denied.json() == missing.json()
    with db.reader.begin() as connection:
        rejects(connection, "SELECT * FROM rh_team.recommendation_project_context(1)")
    with db.owner.connect() as connection:
        assert connection.exec_driver_sql("""
            SELECT count(*) FROM pg_proc AS p JOIN pg_namespace AS n ON n.oid=p.pronamespace
            WHERE n.nspname='rh_team' AND p.proname='recommendation_project_context'
              AND p.prosecdef AND pg_get_userbyid(p.proowner)='rh_recommend'
              AND has_function_privilege('rh_app', p.oid, 'execute')
              AND NOT has_function_privilege('rh_credential_reader', p.oid, 'execute')
        """).scalar_one() == 1
        connection.rollback()
        migrate(connection, "0025_team_builder_reads", downgrade=True)
        assert connection.exec_driver_sql("""
            SELECT to_regprocedure('rh_team.recommendation_project_context(bigint)')
        """).scalar_one() is None
    assert client.get(rankings(linked), headers=lead).json()["items"] == [ranked]


def test_fresh_restricted_startup_at_context_revision(recommendation_db, runtime_settings):
    db = recommendation_db
    with db.owner.connect() as connection:
        migrate(connection, "0026_team_builder_context")
    initialize(db.app, "rh_app")
    initialize(db.reader, "rh_credential_reader")
    app = create_app(runtime_settings)
    with TestClient(app) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 200
        response = client.get(
            f"/api/v1/projects/{db.people.project}/recommendation-context",
            headers={"Authorization": "Bearer " + app.state.tokens.issue(db.people.leader)},
        )
        assert response.status_code == 200
        assert response.json()["remaining_capacity"] == 3


@pytest.mark.parametrize(("alter_routine", "role"), [
    ("ALTER FUNCTION rh_team.recommendation_project_context(bigint) SET row_security = off", "rh_app"),
    ("REVOKE EXECUTE ON FUNCTION rh_team.recommendation_project_context(bigint) FROM rh_app", "rh_app"),
    ("GRANT EXECUTE ON FUNCTION rh_team.recommendation_project_context(bigint) TO rh_credential_reader",
     "rh_credential_reader"),
])
def test_fresh_startup_rejects_invalid_context_routine(recommendation_db, runtime_settings, alter_routine, role):
    with recommendation_db.owner.connect() as connection:
        migrate(connection, "0026_team_builder_context")
        connection.exec_driver_sql(alter_routine)
        connection.commit()
    engine = recommendation_db.app if role == "rh_app" else recommendation_db.reader
    with pytest.raises(RuntimeIdentityError, match="Unexpected PostgreSQL recommendation privileges"):
        initialize(engine, role)
    with pytest.raises(RuntimeError, match="Required restricted PostgreSQL authentication connections unavailable"):
        with TestClient(create_app(runtime_settings)):
            pytest.fail("Restricted startup accepted an invalid context routine")


def test_context_matches_canonical_gaps_at_threshold_and_full_coverage(recommendation_db, runtime_settings):
    db = recommendation_db
    people = db.people
    with db.owner.connect() as connection:
        migrate(connection, "0026_team_builder_context")
    with db.owner.begin() as connection:
        first, second = required_skills(connection, people.project, (2, 1))
        add_member(connection, people.project, people.other, ended=LATER)
        add_member(connection, people.project, people.outsider)
        proficiency(connection, people.other, first, 5)
        proficiency(connection, people.leader, first, 2)
        proficiency(connection, people.leader, second, 3)
        proficiency(connection, people.candidate, first, 3)

    app = create_app(runtime_settings)
    with TestClient(app) as client:
        def headers(user):
            return {"Authorization": "Bearer " + app.state.tokens.issue(user)}

        context_path = f"/api/v1/projects/{people.project}/recommendation-context"
        no_candidates = client.get(context_path, headers=headers(people.leader)).json()
        assert client.get(rankings(people.project), headers=headers(people.leader)).json() == {"items": []}
        assert (no_candidates["capacity"], no_candidates["active_members"], no_candidates["remaining_capacity"]) == (4, 2, 2)
        assert [skill["qualified_active_members"] for skill in no_candidates["required_skills"]] == ["0", "1"]
        assert [skill["gap"] for skill in no_candidates["required_skills"]] == [2, 0]
        assert client.post(CONSENT, json={"version": 1}, headers=headers(people.candidate)).status_code == 200

        def compare(total, gaps):
            context = client.get(context_path, headers=headers(people.leader)).json()
            item, = client.get(rankings(people.project), headers=headers(people.leader)).json()["items"]
            with db.app.begin() as connection:
                actor(connection, people.leader)
                canonical = score(connection, people.project, people.candidate)
            assert context["total_gap"] == item["explanation"]["total_gap"] == str(canonical.total_gap) == str(total)
            assert [skill["gap"] for skill in context["required_skills"]] == gaps
            assert item["explanation"]["matched_skills"] == canonical.matched_skills

        compare(2, [2, 0])
        with db.owner.begin() as connection:
            proficiency(connection, people.leader, first, 3)
        compare(1, [1, 0])
        with db.owner.begin() as connection:
            proficiency(connection, people.outsider, first, 4)
        compare(0, [0, 0])
    print("RH019_CONTEXT slots=2,1 threshold=3 history=excluded gaps=2,1,0 canonical_http=agree")
