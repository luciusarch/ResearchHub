"""Prepare isolated RH-017 project, role, reporting and cursor cases."""

import argparse
import json
import os
from pathlib import Path
from re import fullmatch

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.db.session import build_engine
from app.seed.loader import HEAD
from core_api.dashboard_fixture import student
from core_api.runtime_smoke import require
from integrity.fixtures import add_advisor, add_member, add_project, add_task


def prepare(state: Path, database: str):
    settings = Settings()
    require(settings.app_env == "testing" and settings.postgres_host == "db"
            and settings.postgres_db == database and fullmatch(r"researchhub_seed_rh013_[0-9a-f]{12}", database),
            "Use the isolated browser fixture database.")
    data = json.loads(state.read_text(encoding="utf-8"))
    require("workspace" not in data and "opportunity_workflow" in data, "Use a fresh browser fixture.")
    engine = build_engine(settings)
    try:
        with engine.begin() as db:
            require(db.scalar(text("SELECT current_database()")) == database, "Unexpected database.")
            require(db.scalar(text("SELECT version_num FROM public.alembic_version")) == HEAD, "Unexpected revision.")
            actors = {}
            for role, name in (
                ("leader", "Arda Sönmez (Kurgu)"), ("member", "Irmak Deniz (Kurgu)"),
                ("candidate", "Bora Aydın (Kurgu)"), ("spare", "Duru Akın (Kurgu)"),
                ("advisor", "Mert Kaya (Kurgu)"),
            ):
                uid, credentials = student(db, f"workspace-{role}", name)
                actors[role] = uid
                data["actors"][f"workspace_{role}"] = credentials
            db.execute(text("""
                INSERT INTO public.user_roles (user_id, role_id)
                SELECT :advisor, id FROM public.roles WHERE code='advisor'
            """), {"advisor": actors["advisor"]})
            leader = actors["leader"]
            member = actors["member"]
            active = add_project(db, leader, capacity=3, state="active")
            cursor = add_project(db, leader, capacity=3, state="active")
            planning = add_project(db, leader)
            db.execute(text("UPDATE public.projects SET title=:title, summary=:summary WHERE id=:id"), [
                {"id": active, "title": "Kurgu Saha Veri Çalışması", "summary": "İklim ölçümleri, ekip izleme ve araştırma denetimi."},
                {"id": cursor, "title": "Kurgu Laboratuvar Arşivi", "summary": "Veri sırası ve opak görev imleci deneyi."},
                {"id": planning, "title": "Kurgu Planlama Projesi", "summary": "Durum yetkisi deney kaydı."},
            ])
            add_member(db, active, member)
            add_advisor(db, active, actors["advisor"])
            milestone = db.scalar(text("""
                INSERT INTO public.milestones (project_id,title,due_at,status)
                VALUES (:id,'Kurgu Saha Teslimi',statement_timestamp()+interval '3 days','open')
                RETURNING id
            """), {"id": active})
            db.execute(text("""
                INSERT INTO public.project_skills (project_id,skill_id,required_level,required_count)
                SELECT :id,id,3,2 FROM public.skills ORDER BY id LIMIT 1
            """), {"id": active})
            target = add_task(db, active, member)
            second = add_task(db, active, leader)
            third = add_task(db, active, leader)
            done = add_task(db, active, leader)
            db.execute(text("UPDATE public.tasks SET title=:title WHERE id=:id"), [
                {"id": target, "title": "Kurgu Saha Ölçümlerini Doğrula"},
                {"id": second, "title": "Kurgu Bulguları Derle"},
                {"id": third, "title": "Kurgu Veri Kodlamasını Hazırla"},
                {"id": done, "title": "Kurgu Ölçüm Yöntemini Belgele"},
            ])
            db.execute(text("""
                UPDATE public.tasks SET status='review', milestone_id=:milestone WHERE id=:id
            """), {"id": target, "milestone": milestone})
            db.execute(text("UPDATE public.tasks SET status='done', completed_at=statement_timestamp() WHERE id=:id"), {"id": done})
            task_ids = []
            for i in range(1, 15):
                task = add_task(db, cursor, leader)
                task_ids.append(str(task))
                db.execute(text("UPDATE public.tasks SET title=:title, priority=:priority WHERE id=:id"),
                           {"id": task, "title": f"Kurgu İmleç Görevi {i:02d}", "priority": "high" if i <= 3 else "normal"})
        data["workspace"] = {
            **{role: str(uid) for role, uid in actors.items()},
            "active": str(active), "cursor": str(cursor), "planning": str(planning),
            "target": str(target), "other_task": str(second), "done": str(done), "cursor_tasks": task_ids,
        }
        with os.fdopen(os.open(state, os.O_WRONLY | os.O_TRUNC, 0o600), "w", encoding="utf-8") as destination:
            json.dump(data, destination)
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--database", required=True)
    args = parser.parse_args()
    try:
        prepare(args.state, args.database)
    except DBAPIError as error:
        sqlstate = getattr(error.orig, "sqlstate", None)
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        raise SystemExit(f"Workspace fixture database error ({sqlstate}, {constraint}).") from None
    except Exception as error:
        raise SystemExit(f"Workspace fixture preparation failed ({type(error).__name__}).") from None
