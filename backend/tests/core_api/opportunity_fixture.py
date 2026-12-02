"""Prepare bounded submission cases in the disposable browser database."""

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
from integrity.fixtures import add_member, add_opportunity, add_project


def prepare(state: Path, database: str):
    settings = Settings()
    require(settings.app_env == "testing" and settings.postgres_host == "db"
            and settings.postgres_db == database and fullmatch(r"researchhub_seed_rh013_[0-9a-f]{12}", database),
            "Use the isolated browser fixture database.")
    data = json.loads(state.read_text(encoding="utf-8"))
    require("opportunity_workflow" not in data and "dashboard" in data, "Use a fresh browser fixture.")
    engine = build_engine(settings)
    try:
        with engine.begin() as db:
            require(db.scalar(text("SELECT current_database()")) == database, "Unexpected database.")
            require(db.scalar(text("SELECT version_num FROM public.alembic_version")) == HEAD, "Unexpected revision.")
            ready = db.execute(text("""
                SELECT p.id AS project, p.opportunity_id AS opportunity, p.title AS project_title,
                       o.title AS opportunity_title, o.coordinator_id AS coordinator, p.created_by AS leader
                FROM public.projects p JOIN public.opportunities o ON o.id=p.opportunity_id
                WHERE p.id=:id
            """), {"id": data["application"]}).mappings().one()
            member, member_login = student(db, "opportunity-member", "Selin Erdem (Kurgu)")
            cases = {"ready": {name: str(ready[name]) for name in ("project", "opportunity", "leader")}
                      | {name: ready[name] for name in ("project_title", "opportunity_title")}}
            for i in range(1, 14):
                challenge = add_opportunity(db, ready["coordinator"], limit=4)
                title = f"Kurgu Araştırma Çağrısı {i:02d}"
                db.execute(text("""
                    UPDATE public.opportunities SET title=:title, organizer='RH016 Kurgu Araştırma Kurumu',
                        category='RH016 Deneysel Araştırma', eligibility_text='Sentetik uygunluk koşulu.'
                    WHERE id=:id
                """), {"title": title, "id": challenge})
                if i not in (1, 2):
                    continue
                case = "closed" if i == 1 else "lost"
                project_title = "Kapanış gözlem projesi (Kurgu)" if i == 1 else "Saha kayıtları projesi (Kurgu)"
                project = add_project(db, ready["leader"], opportunity=challenge, state="active" if i == 2 else "planning")
                add_member(db, project, member)
                db.execute(text("UPDATE public.projects SET title=:title WHERE id=:id"), {"title": project_title, "id": project})
                cases[case] = {"project": str(project), "opportunity": str(challenge), "leader": str(ready["leader"]),
                               "project_title": project_title, "opportunity_title": title}
        data["actors"]["opportunity_member"] = member_login
        data["opportunity_workflow"] = cases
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
        state = getattr(error.orig, "sqlstate", None)
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        raise SystemExit(f"Opportunity fixture database error ({state}, {constraint}).") from None
    except Exception as error:
        raise SystemExit(f"Opportunity fixture preparation failed ({type(error).__name__}).") from None
