"""Prepare a disposable fixture and verify the restricted API over real Compose HTTP."""

import argparse
from datetime import timedelta
import json
import os
from pathlib import Path
import re
from secrets import token_urlsafe
from sys import stderr

import httpx
from sqlalchemy import text

from app.auth.passwords import hash_password
from app.core.config import Settings
from app.db.session import build_engine
from app.seed.dataset import generate
from app.seed.loader import HEAD, run_seed
from procedures.fixtures import account_with_role, approval_fixture, fixture_id, leader


class SmokeFailure(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise SmokeFailure(message)


def prepare(state: Path, database: str):
    settings = Settings()
    require(settings.app_env == "testing" and settings.postgres_host == "db"
            and settings.postgres_db == database and re.fullmatch(r"researchhub_seed_rh013_[0-9a-f]{8,32}", database),
            "Select an isolated Compose DB named researchhub_seed_rh013_<hex>.")
    require(not state.exists(), "Use a new private fixture state file.")
    engine = build_engine(settings)
    try:
        with engine.connect() as db:
            require(db.scalar(text("SELECT current_database()")) == database, "Unexpected fixture target.")
            require(db.scalar(text("SELECT version_num FROM public.alembic_version")) == HEAD, "Upgrade fixture DB to head.")
            reference = db.scalar(text("SELECT clock_timestamp()")) - timedelta(hours=1)
        manifest = run_seed(engine, settings, database, generate("smoke", 42, reference))
        require(manifest["outcome"] == "loaded", "Use a fresh isolated fixture database.")
        with engine.begin() as db:
            project = fixture_id(db, manifest, "spare_team", "project_id")
            target_application = fixture_id(db, manifest, "application_ready", "project_id")
            task = fixture_id(db, manifest, "task_update", "task_id")
            task_project, assignee = db.execute(text("""
                SELECT project_id,assignee_id FROM public.tasks WHERE id=:task
            """), {"task": task}).one()
            finance = approval_fixture(db, manifest)
            budget_project = db.scalar(text("SELECT project_id FROM public.budgets WHERE id=:budget"),
                                       {"budget": finance["budget"]})
            student = leader(db, project)
            outsiders = db.execute(text("""
                SELECT u.id FROM public.users AS u JOIN public.user_roles AS ur ON ur.user_id=u.id
                JOIN public.roles AS r ON r.id=ur.role_id
                WHERE u.is_active AND r.code='student' AND u.id<>:student
                ORDER BY u.id LIMIT 1
            """), {"student": student})
            actors = {
                "student": student, "task_actor": assignee, "applicant": leader(db, target_application),
                "coordinator": finance["actor"], "admin": account_with_role(db, "admin"),
                "outsider": outsiders.scalar_one(),
            }
            login = {}
            for user in set(actors.values()):
                password = token_urlsafe(32)
                email = db.scalar(text("""
                    UPDATE public.users SET password_hash=:encoded WHERE id=:id RETURNING email
                """), {"id": user, "encoded": hash_password(password)})
                login[user] = {"email": email, "password": password}
            fixture = {
                "actors": {key: login[user] for key, user in actors.items()},
                "spare": project, "candidate": fixture_id(db, manifest, "spare_team", "candidate_id"),
                "application": target_application, "task": task, "task_project": task_project,
                "budget_project": budget_project, "expense": finance["expense"],
            }
        with os.fdopen(os.open(state, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as output:
            json.dump(fixture, output)
        print(f"RH013_RUNTIME seed_fingerprint={manifest['fingerprint']} augmented_passwords={len(login)}")
    finally:
        engine.dispose()


def exercise(state: Path):
    fixture = json.loads(state.read_text(encoding="utf-8"))
    with httpx.Client(base_url="http://backend:8000", timeout=8, trust_env=False) as client:
        def call(method, path, expected, *, auth=None, data=None):
            headers = {"Authorization": "Bearer " + auth} if auth is not None else {}
            response = client.request(method, path, json=data, headers=headers)
            require(response.status_code == expected, f"Unexpected HTTP status for {method} {path}: {response.status_code}.")
            return response.json()

        auth = {name: call("POST", "/api/v1/auth/login", 200, data=account)["access_token"]
                for name, account in fixture["actors"].items()}
        student, task_actor = auth["student"], auth["task_actor"]
        require(bool(call("GET", "/api/v1/opportunities", 200, auth=student)["items"]), "No authorized opportunities.")
        created = call("POST", "/api/v1/projects", 201, auth=student, data={
            "title": "RH-013 synthetic runtime", "summary": "Restricted API acceptance",
            "starts_at": "2026-01-01T00:00:00Z", "independent_team_limit": 4,
        })["project_id"]
        require(call("GET", f"/api/v1/projects/{created}", 200, auth=student)["id"] == created, "Project read-back mismatch.")
        require(call("POST", f"/api/v1/projects/{fixture['spare']}/members", 200, auth=student,
                     data={"candidate_id": str(fixture["candidate"])})["member_user_id"] == str(fixture["candidate"]),
                "Member read-back mismatch.")
        require(any(row["user_id"] == str(fixture["candidate"]) for row in
                    call("GET", f"/api/v1/projects/{fixture['spare']}/members", 200, auth=student)["items"]),
                "Committed team row missing.")
        progress = f"/api/v1/projects/{fixture['task_project']}/progress"
        before = call("GET", progress, 200, auth=task_actor)
        for previous, following in (("todo", "in_progress"), ("in_progress", "review"), ("review", "done")):
            result = call("PATCH", f"/api/v1/tasks/{fixture['task']}/status", 200, auth=task_actor,
                          data={"expected_status": previous, "new_status": following})
            require(result["applied_status"] == following, "Unexpected task transition.")
        after = call("GET", progress, 200, auth=task_actor)
        require(after["done_count"] == before["done_count"] + 1, "Progress did not advance after task completion.")
        submitted = call("POST", f"/api/v1/projects/{fixture['application']}/applications",
                         201, auth=auth["applicant"])["application_id"]
        require(call("GET", f"/api/v1/applications/{submitted}", 200, auth=auth["applicant"])["status"] == "submitted",
                "Application read-back mismatch.")
        budget = f"/api/v1/projects/{fixture['budget_project']}/budget"
        require(call("GET", budget, 200, auth=auth["coordinator"])["remaining_amount"] == "42.25", "Unexpected initial balance.")
        require(call("POST", f"/api/v1/expenses/{fixture['expense']}/approve", 200,
                     auth=auth["coordinator"])["remaining_amount"] == "22.25", "Unexpected approval result.")
        require(call("GET", budget, 200, auth=auth["coordinator"])["approved_amount"] == "77.75", "Budget read-back mismatch.")
        call("GET", f"/api/v1/projects/{created}", 404, auth=auth["outsider"])
        profiles = call("GET", "/api/v1/students/masked", 200, auth=student)["items"]
        require(bool(profiles) and all(set(r) == {"user_id", "display_name", "masked_email", "masked_phone"} for r in profiles),
                "Unexpected masked projection.")
        events = call("GET", "/api/v1/admin/audit-events", 200, auth=auth["admin"])["items"]
        require(len(events) == 7 and {row["action"] for row in events} == {
            "project_created", "member_added", "task_status_changed", "application_submitted", "expense_approved",
        } and all(set(row) == {"id", "actor_id", "action", "entity_type", "entity_id", "occurred_at"} for row in events),
                "Unexpected audit metadata.")
        call("GET", "/api/v1/projects", 401, auth="invalid")
        require(call("GET", "/health/live", 200) == {"status": "alive"}
                and call("GET", "/health/ready", 200) == {"status": "ready"}, "API health mismatch.")
    print("RH013_RUNTIME login=200 opportunities=200 create=201 project=200 member=200 task=200 "
          "application=201 expense=200 budget=22.25 progress_advanced=true cross_scope=404 "
          "masked=200 audit_events=7 invalid_token=401 live=alive ready=ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "exercise"))
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--database")
    args = parser.parse_args()
    try:
        if args.mode == "prepare":
            prepare(args.state, args.database)
        else:
            exercise(args.state)
    except SmokeFailure as error:
        print(str(error), file=stderr)
        raise SystemExit(1) from None
    except Exception as error:
        print(f"Runtime fixture error: {type(error).__name__}", file=stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
