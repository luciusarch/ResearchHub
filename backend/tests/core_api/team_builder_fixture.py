"""Add synthetic recommendation actors to the isolated browser fixture."""

import argparse
import json
from pathlib import Path
from re import fullmatch

from sqlalchemy import text

from app.core.config import Settings
from app.db.session import build_engine
from app.seed.loader import HEAD
from core_api.dashboard_fixture import student
from core_api.runtime_smoke import require
from integrity.fixtures import add_opportunity, add_project
from recommendations.conftest import account
from recommendations.test_scoring import proficiency, required_skills


def prepare(state: Path, database: str):
    settings = Settings()
    require(settings.app_env == "testing" and settings.postgres_host == "db"
            and settings.postgres_db == database and fullmatch(r"researchhub_seed_rh013_[0-9a-f]{12}", database),
            "Use the isolated browser fixture database.")
    data = json.loads(state.read_text(encoding="utf-8"))
    require("team_builder" not in data, "Use a fresh browser fixture.")
    engine = build_engine(settings)
    try:
        with engine.begin() as db:
            require(db.scalar(text("SELECT current_database()")) == database, "Unexpected database.")
            require(db.scalar(text("SELECT version_num FROM public.alembic_version")) == HEAD, "Unexpected revision.")
            actors = {}
            for role, name in (("leader", "Deniz Tan (Kurgu)"), ("candidate", "Ekin Say (Kurgu)"),
                               ("scorer", "Selin Irmak (Kurgu)")):
                uid, credentials = student(db, f"team-builder-{role}", name)
                actors[role] = str(uid)
                data["actors"][f"team_builder_{role}"] = credentials
            project = add_project(db, int(actors["leader"]), capacity=4, state="active")
            db.execute(text("UPDATE public.projects SET title='Kurgu Ekip Önerisi' WHERE id=:id"), {"id": project})
            coordinator = account(db, "team-builder-coordinator", "coordinator")
            opportunity = add_opportunity(db, coordinator, limit=6)
            db.execute(text("UPDATE public.opportunities SET category='Computing' WHERE id=:id"), {"id": opportunity})
            scored = add_project(db, int(actors["leader"]), opportunity=opportunity, state="active")
            db.execute(text("UPDATE public.projects SET title='Kurgu Beceri Eşleştirmesi' WHERE id=:id"), {"id": scored})
            for skill in required_skills(db, scored, (2, 1, 1)):
                proficiency(db, int(actors["scorer"]), skill, 3)
        data["team_builder"] = {**actors, "project": str(project), "scored": str(scored)}
        state.write_text(json.dumps(data), encoding="utf-8")
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--database", required=True)
    args = parser.parse_args()
    try:
        prepare(args.state, args.database)
    except Exception as error:
        raise SystemExit(f"Team builder fixture preparation failed ({type(error).__name__}).") from None
