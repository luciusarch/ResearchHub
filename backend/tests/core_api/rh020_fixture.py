"""Prepare RH-020 browser fixtures in the disposable acceptance cluster."""
import argparse
import json
from pathlib import Path
from re import fullmatch
from secrets import token_urlsafe

from app.auth.passwords import hash_password
from app.core.config import Settings
from app.db.session import build_engine
from core_api.runtime_smoke import require
from integrity.fixtures import add_member, add_project, execute
from recommendations.conftest import account

REVISION = "0030_library_runtime_contract"
BIG_ID = 9_007_199_254_741_011


def person(db, data, slug, role="student"):
    name = "rh020-" + slug
    user = account(db, name, role)
    password = token_urlsafe(32)
    email = execute(db, """
        UPDATE public.users SET password_hash=:password, display_name=:name WHERE id=:user RETURNING email
    """, password=hash_password(password), name="Kurgu RH-020 " + slug, user=user).scalar_one()
    data["actors"][slug] = {"email": email, "password": password}
    return user


def project(db, owner, title, **fields):
    identifier = add_project(db, owner, **fields)
    execute(db, "UPDATE public.projects SET title=:title WHERE id=:id", title=title, id=identifier)
    return identifier


def resource(db, project_id, creator, title, doi=None, url=None):
    return execute(db, """
        INSERT INTO public.research_resources (project_id, created_by, title, doi, url)
        VALUES (:project, :creator, :title, :doi, :url) RETURNING id
    """, project=project_id, creator=creator, title=title, doi=doi, url=url).scalar_one()


def library(db, data):
    leader = person(db, data, "library-leader")
    member = person(db, data, "library-member")
    outsider = person(db, data, "library-outsider")
    first = project(db, leader, "Kurgu Kütüphane Atlası", state="active")
    other = project(db, leader, "Kurgu Kütüphane Karşılaştırması", state="active")
    locked = project(db, outsider, "Kurgu Gizli Kütüphane", state="active")
    editing = project(db, leader, "Kurgu Kütüphane Sürümleri", state="active")
    loss = project(db, leader, "Kurgu Kütüphane Belirsiz Yanıt", state="active")
    for index in range(1, 14):
        resource(db, first, leader, f"Kurgu dizin kaynağı {index:02}",
                 doi=f"10.1234/rh020-index-{index:02}" if index % 2 else None,
                 url=f"https://example.invalid/index/{index}" if index % 2 == 0 else None)
    add_member(db, editing, member)
    db.exec_driver_sql(f"SELECT setval('public.research_resources_id_seq', {BIG_ID}, false)")
    original = resource(db, editing, leader, "Kurgu sürümlü kaynak", doi="10.1234/rh020-original")
    return dict(first=first, other=other, locked=locked, editing=editing, loss=loss,
                original=original, leader=leader, member=member)


def prepare(state, database):
    settings = Settings()
    require(settings.app_env == "testing" and settings.postgres_host == "db" and settings.postgres_db == database
            and fullmatch(r"researchhub_seed_rh013_[0-9a-f]{12}", database), "Expected isolated RH-020 database.")
    data = json.loads(state.read_text(encoding="utf-8"))
    require("library" not in data, "Expected a fresh fixture.")
    engine = build_engine(settings)
    try:
        with engine.begin() as db:
            require(db.exec_driver_sql("SELECT current_database()").scalar_one() == database, "Unexpected database.")
            require(db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == REVISION,
                    "Unexpected RH-020 migration.")
            data["library"] = {name: str(value) for name, value in library(db, data).items()}
        state.write_text(json.dumps(data), encoding="utf-8")
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--database", required=True)
    try:
        args = parser.parse_args()
        prepare(args.state, args.database)
    except Exception as error:
        raise SystemExit(f"RH-020 fixture preparation failed ({type(error).__name__}).") from None
