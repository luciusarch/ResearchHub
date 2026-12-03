"""Prepare isolated finance scenarios without changing earlier browser fixtures."""

import argparse
import json
import os
from decimal import Decimal
from pathlib import Path
from re import fullmatch

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.db.session import build_engine
from app.seed.loader import HEAD
from core_api.dashboard_fixture import student
from core_api.runtime_smoke import require
from integrity.fixtures import add_advisor, add_expense, add_member, add_opportunity, add_project, approve


def named_expense(db, budget, requester, amount, title):
    expense = add_expense(db, budget, requester, Decimal(amount))
    db.execute(text("UPDATE public.expenses SET category=:title WHERE id=:id"), {"title": title, "id": expense})
    return str(expense)


def finance_cases(db, actors):
    owner = actors["owner"]
    leader = actors["leader"]
    member = actors["member"]
    opportunity = add_opportunity(db, owner, limit=5)
    db.execute(text("UPDATE public.opportunities SET status='closed' WHERE id=:id"), {"id": opportunity})
    cases = {}
    for key, title, currency, allocation in (
        ("primary", "Kurgu Saha ve Laboratuvar Bütçesi", "TRY", "100.00"),
        ("precision", "Kurgu Araştırma Hassasiyet Bütçesi", "TRY", "100.00"),
        ("insufficient", "Kurgu Yetersiz Tahsis Bütçesi", "TRY", "100.00"),
        ("exact", "Kurgu Tam Tahsis Bütçesi", "TRY", "100.00"),
        ("race", "Kurgu Eşzamanlı Gider Bütçesi", "TRY", "100.00"),
        ("lost", "Kurgu Yanıt Kaybı Bütçesi", "TRY", "100.00"),
        ("zero", "Kurgu Sıfır Tahsis Araştırması", "USD", "0.00"),
        ("empty", "Kurgu Gidersiz Araştırma Bütçesi", "USD", "250.00"),
        ("independent", "Kurgu Bağımsız Araştırma Bütçesi", "TRY", "100.00"),
        ("missing", "Kurgu Tahsissiz Araştırma Projesi", "TRY", None),
    ):
        independent = key == "independent"
        project = add_project(db, owner if independent else leader, None if independent else opportunity, state="active")
        db.execute(text("UPDATE public.projects SET title=:title WHERE id=:id"), {"title": title, "id": project})
        case = {"project": str(project), "title": title}
        cases[key] = case
        if allocation is None:
            continue
        add_member(db, project, member)
        budget = db.scalar(text("""
            INSERT INTO public.budgets (project_id, allocated_amount, currency)
            VALUES (:project, :amount, :currency) RETURNING id
        """), {"project": project, "amount": Decimal(allocation), "currency": currency})
        case["budget"] = str(budget)
        if key in {"zero", "empty"}:
            continue
        if independent:
            case["target"] = named_expense(db, budget, member, "5.00", "Kurgu bağımsız gider")
            continue
        baseline = named_expense(db, budget, member, "57.75", "Kurgu önceki onaylı gider")
        approve(db, baseline, owner)
        case["baseline"] = baseline
        if key == "primary":
            add_advisor(db, project, actors["advisor"])
            for i in range(1, 13):
                item = named_expense(db, budget, member, "0.01", f"Kurgu iptal edilen gider {i:02d}")
                db.execute(text("UPDATE public.expenses SET status='cancelled' WHERE id=:id"), {"id": item})
            rejected = named_expense(db, budget, member, "2.00", "Kurgu reddedilen gider")
            db.execute(text("""
                UPDATE public.expenses SET status='rejected', decided_by=:actor, decided_at=statement_timestamp() WHERE id=:id
            """), {"actor": owner, "id": rejected})
            case.update(
                rejected=rejected,
                self=named_expense(db, budget, owner, "5.00", "Kurgu koordinatörün kendi gideri"),
                own=named_expense(db, budget, leader, "1.00", "Kurgu proje liderinin gideri"),
                target=named_expense(db, budget, member, "20.00", "Kurgu saha ölçüm düzeneği"),
            )
        elif key == "precision":
            for amount in ("999999999999.99", "999999999999.99", "80.00"):
                named_expense(db, budget, member, amount, "Kurgu hesap hassasiyeti gideri")
        else:
            amount = {"insufficient": "60.00", "exact": "42.25", "race": "30.00", "lost": "20.00"}[key]
            case["target"] = named_expense(db, budget, member, amount, "Kurgu deney gideri")
            if key == "race":
                case["other"] = named_expense(db, budget, member, amount, "Kurgu yarışan gider")
    return {"cases": cases, "opportunity": str(opportunity)}


def prepare(state: Path, database: str):
    settings = Settings()
    require(settings.app_env == "testing" and settings.postgres_host == "db"
            and settings.postgres_db == database and fullmatch(r"researchhub_seed_rh013_[0-9a-f]{12}", database),
            "Use the isolated browser fixture database.")
    data = json.loads(state.read_text(encoding="utf-8"))
    require("finance" not in data and "workspace" in data, "Use a fresh browser fixture.")
    engine = build_engine(settings)
    try:
        with engine.begin() as db:
            require(db.scalar(text("SELECT current_database()")) == database, "Unexpected database.")
            require(db.scalar(text("SELECT version_num FROM public.alembic_version")) == HEAD, "Unexpected revision.")
            actors = {}
            for key, role, name in (
                ("owner", "coordinator", "Seda Demir (Kurgu)"), ("leader", None, "Selin Eren (Kurgu)"),
                ("member", None, "Ayça Can (Kurgu)"), ("advisor", "advisor", "Ozan Karaca (Kurgu)"),
                ("unrelated", "coordinator", "Ece Tekin (Kurgu)"), ("admin", "admin", "Buket Erim (Kurgu)"),
            ):
                uid, login = student(db, f"finance-{key}", name)
                actors[key] = uid
                data["actors"][f"finance_{key}"] = login
                if role:
                    db.execute(text("""
                        INSERT INTO public.user_roles (user_id, role_id)
                        SELECT :actor, id FROM public.roles WHERE code=:role
                    """), {"actor": uid, "role": role})
            data["finance"] = {**finance_cases(db, actors), "actors": {name: str(uid) for name, uid in actors.items()}}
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
        raise SystemExit(f"Budget fixture database error ({sqlstate}, {constraint}).") from None
    except Exception as error:
        raise SystemExit(f"Budget fixture preparation failed ({type(error).__name__}).") from None
