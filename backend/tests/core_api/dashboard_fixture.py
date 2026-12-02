"""Add a bounded dashboard scenario to the disposable browser database."""

import argparse
from datetime import timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
from re import fullmatch
from secrets import token_urlsafe

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.passwords import hash_password
from app.core.config import Settings
from app.db.session import build_engine
from app.seed.loader import HEAD
from core_api.runtime_smoke import require
from integrity.fixtures import add_budget, add_expense, add_member, add_project, add_task, approve


def student(db, slug, display_name):
    email = f"seed-dashboard-{slug}@researchhub.example"
    password = token_urlsafe(32)
    user_id = db.scalar(text("""
        INSERT INTO public.users (email, display_name, password_hash, is_active, created_at)
        VALUES (:email, :name, :digest, true, statement_timestamp()) RETURNING id
    """), {"email": email, "name": display_name, "digest": hash_password(password)})
    db.execute(text("""
        INSERT INTO public.user_roles (user_id, role_id)
        SELECT :user_id, id FROM public.roles WHERE code = 'student'
    """), {"user_id": user_id})
    return user_id, {"email": email, "password": password}


def prepare(state: Path, database: str):
    settings = Settings()
    require(settings.app_env == "testing" and settings.postgres_host == "db"
            and settings.postgres_db == database and fullmatch(r"researchhub_seed_rh013_[0-9a-f]{12}", database),
            "Use the isolated browser fixture database.")
    stored = json.loads(state.read_text(encoding="utf-8"))
    require("dashboard" not in stored, "Use a fresh browser fixture.")
    engine = build_engine(settings)
    try:
        with engine.begin() as db:
            require(db.scalar(text("SELECT current_database()")) == database, "Unexpected database.")
            require(db.scalar(text("SELECT version_num FROM public.alembic_version")) == HEAD, "Unexpected migration.")
            leader, leader_login = student(db, "leader", "Deniz Akın (Kurgu)")
            member, member_login = student(db, "member", "Ekin Yıldız (Kurgu)")
            project = add_project(db, leader, state="active")
            second = add_project(db, leader, state="active")
            add_member(db, project, member)
            db.execute(text("UPDATE public.projects SET title=:title WHERE id=:project"),
                       [{"project": project, "title": "Sürdürülebilir Kampüs Araştırma Altyapısı"},
                        {"project": second, "title": "Açık Veri ve İklim Gözlemleri"}])
            now = db.scalar(text("SELECT statement_timestamp()"))
            task = add_task(db, project, member, due_at=now + timedelta(days=2))
            next_task = add_task(db, project, leader, due_at=now + timedelta(days=3))
            later_task = add_task(db, project, leader, due_at=now + timedelta(days=4))
            done_task = add_task(db, project, leader)
            db.execute(text("UPDATE public.tasks SET status=:status, completed_at=:completed WHERE id=:task"),
                       [{"task": task, "status": "review", "completed": None},
                        {"task": later_task, "status": "in_progress", "completed": None},
                        {"task": done_task, "status": "done", "completed": now}])
            db.execute(text("UPDATE public.tasks SET title=:title, priority=:priority WHERE id=:task"),
                       [{"task": task, "title": "Pilot ölçüm sonuçlarını doğrula", "priority": "high"},
                        {"task": next_task, "title": "Literatür taramasını tamamla", "priority": "normal"},
                        {"task": later_task, "title": "Saha ölçüm planını hazırla", "priority": "low"}])
            budget = add_budget(db, project, Decimal("100.00"))
            approved = add_expense(db, budget, member, Decimal("57.75"))
            approve(db, approved, leader)
            for amount in ("999999999999.99", "999999999999.99", "80.00"):
                add_expense(db, budget, member, Decimal(amount))
            db.execute(text("""
                INSERT INTO public.budgets (project_id, allocated_amount, currency)
                VALUES (:project, 250.00, 'USD')
            """), {"project": second})
            # Store identifiers as strings before crossing into JavaScript.
            stored["dashboard"] = {"project": str(project), "task": str(task), "leader": str(leader)}
            stored["actors"].update({"dashboard_leader": leader_login, "dashboard_member": member_login})
        with os.fdopen(os.open(state, os.O_WRONLY | os.O_TRUNC, 0o600), "w", encoding="utf-8") as destination:
            json.dump(stored, destination)
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--database", required=True)
    args = parser.parse_args()
    try:
        prepare(args.state, args.database)
    except DBAPIError as error:
        # Report only catalog identifiers, since exception chains can include fixture parameters.
        sqlstate = getattr(error.orig, "sqlstate", None)
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        raise SystemExit(f"Dashboard fixture database error ({sqlstate}, {constraint}).") from None
    except Exception as error:
        raise SystemExit(f"Dashboard fixture preparation failed ({type(error).__name__}).") from None


if __name__ == "__main__":
    main()
