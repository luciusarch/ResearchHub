"""Prepare RH-020 browser fixtures in the disposable acceptance cluster."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
from re import fullmatch
from secrets import token_urlsafe

from sqlalchemy.exc import DBAPIError

from app.auth.passwords import hash_password
from app.core.config import Settings
from app.db.session import build_engine
from core_api.runtime_smoke import require
from integrity.fixtures import add_task, add_expense, add_budget, approve, add_advisor, add_member, add_opportunity, add_project, execute
from recommendations.conftest import account

REVISION = "0032_secure_administration"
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


def seed_session(db, project_id, advisor, at, feedback=None, cancelled=False):
    session = execute(db, """
        INSERT INTO public.mentor_sessions (project_id, advisor_id, scheduled_at, status, feedback)
        VALUES (:project, :advisor, CAST(:at AS timestamptz), 'scheduled', :feedback) RETURNING id
    """, project=project_id, advisor=advisor, at=at, feedback=feedback).scalar_one()
    if cancelled:
        execute(db, "UPDATE public.mentor_sessions SET status='cancelled' WHERE id=:id", id=session)
    return session


def mentor(db, data):
    leader = person(db, data, "mentor-leader")
    advisor = person(db, data, "mentor-advisor", "advisor")
    unrelated = person(db, data, "mentor-unrelated", "advisor")
    unassigned = person(db, data, "mentor-unassigned", "advisor")
    coordinator = person(db, data, "mentor-coordinator", "coordinator")
    admin = person(db, data, "mentor-admin", "admin")
    member = person(db, data, "mentor-member")
    pager = person(db, data, "mentor-pager", "advisor")
    recovery = person(db, data, "mentor-recovery", "advisor")
    opportunity = add_opportunity(db, coordinator, limit=4)
    main = project(db, leader, "Kurgu Danışman Projesi", opportunity=opportunity)
    private = project(db, leader, "Kurgu Geçmiş Görüşme Projesi", opportunity=add_opportunity(db, coordinator), state="active")
    recovery_project = project(db, leader, "Kurgu Danışman Kurtarma Projesi", state="active")
    add_member(db, main, member)
    add_member(db, private, member)
    add_advisor(db, main, advisor)
    add_advisor(db, private, unrelated)
    add_advisor(db, recovery_project, recovery)
    seed_session(db, private, unrelated, "2026-02-01T12:00:00Z", "Kurgu planlanmış özel geri bildirim")
    seed_session(db, private, unrelated, "2026-03-01T12:00:00Z", "Kurgu iptal edilmiş özel geri bildirim", True)
    for index in range(1, 14):
        page_project = project(db, leader, f"Kurgu Sayfalı Atama {index:02}", state="active")
        add_advisor(db, page_project, pager)
        seed_session(db, page_project, pager, f"2090-01-{index:02}T12:00:00Z")
    seed_session(db, page_project, pager, "2026-01-25T12:00:00Z", "Kurgu geçmiş tekil satır", True)
    db.exec_driver_sql(f"SELECT setval('public.mentor_sessions_id_seq', {BIG_ID}, false)")
    return dict(main=main, private=private, recovery_project=recovery_project, advisor=advisor,
                unrelated=unrelated, unassigned=unassigned, coordinator=coordinator, admin=admin, member=member,
                pager=pager, recovery=recovery)


def analytics(db, data):
    from procedures.fixtures import leader

    def login(slug, user):
        email = execute(db, "SELECT email FROM users WHERE id=:id", id=user).scalar_one()
        login_data = next((actor for actor in data["actors"].values() if actor["email"] == email), None)
        if login_data is None:
            password = token_urlsafe(32)
            execute(db, "UPDATE users SET password_hash=:password WHERE id=:id", password=hash_password(password), id=user)
            login_data = {"email": email, "password": password}
        data["actors"][slug] = login_data

    fan, budget = execute(db, """
        SELECT p.project_id, b.id
        FROM v_project_progress p JOIN budgets b ON b.project_id=p.project_id
        JOIN v_project_budget_summary f ON f.project_id=p.project_id
        JOIN v_project_success_stats s ON s.project_id=p.project_id
        WHERE p.eligible_count=4 AND p.done_count=1 AND f.remaining_amount=42.25
          AND s.published_avg_score=85.00
    """).one()
    owner = leader(db, fan)
    coordinator = execute(db, """
        SELECT o.coordinator_id FROM projects p JOIN opportunities o ON o.id=p.opportunity_id WHERE p.id=:id
    """, id=fan).scalar_one()
    member = execute(db, """
        SELECT user_id FROM project_members WHERE project_id=:id AND member_role='member' AND ended_at IS NULL
        ORDER BY user_id LIMIT 1
    """, id=fan).scalar_one()
    for slug, user in (("analytics-leader", owner), ("analytics-member", member), ("analytics-coordinator", coordinator)):
        login(slug, user)
    observer = person(db, data, "analytics-outsider")
    admin = person(db, data, "analytics-admin", "admin")
    advisor = person(db, data, "analytics-advisor", "advisor")
    sequence = execute(db, "SELECT last_value,is_called FROM projects_id_seq").one()
    # Fixture modules share a transaction with deferred project triggers.
    execute(db, "SELECT setval('projects_id_seq', 9007199254741500, false)")
    second = project(db, owner, "Kurgu Analitik Döviz", state="active")
    add_member(db, second, member)
    large_member = execute(db, """
        INSERT INTO users (id,email,display_name,password_hash,is_active,created_at) OVERRIDING SYSTEM VALUE
        VALUES (9007199254741511,'rh021-large-member@example.invalid','Kurgu Büyük Kimlik Üyesi','fixture',true,clock_timestamp())
        RETURNING id
    """).scalar_one()
    add_member(db, second, large_member)
    add_advisor(db, second, advisor)
    add_task(db, second)
    execute(db, "INSERT INTO budgets (project_id,currency,allocated_amount) VALUES (:id,'USD',0)", id=second)
    for n in range(12):
        project(db, owner, f"Kurgu Analitik Sayfa {n:02}")
    for value in ("999999999999.99", "999999999999.99"):
        add_expense(db, budget, member, value)
    finance_owner = person(db, data, "analytics-finance-owner")
    finance = project(db, finance_owner, "Kurgu Analitik Gider Onayı",
                      opportunity=add_opportunity(db, coordinator), state="active")
    finance_budget = add_budget(db, finance, Decimal("100.00"))
    prior = add_expense(db, finance_budget, finance_owner, Decimal("57.75"))
    approve(db, prior, coordinator)
    expense = add_expense(db, finance_budget, finance_owner, Decimal("20.00"))
    task = execute(db, "SELECT id FROM tasks WHERE project_id=:id AND status='review' ORDER BY id LIMIT 1", id=fan).scalar_one_or_none()
    if task is None:
        task = execute(db, """
            SELECT id FROM tasks WHERE project_id=:id AND status IN ('todo','in_progress') ORDER BY id LIMIT 1
        """, id=fan).scalar_one()
        execute(db, "UPDATE tasks SET status='review' WHERE id=:id", id=task)
    execute(db, "UPDATE tasks SET title='Kurgu Analitik İnceleme Görevi', assignee_id=:owner WHERE id=:id", id=task, owner=owner)
    zero_owner = person(db, data, "analytics-zero")
    evaluator = person(db, data, "analytics-evaluator", "evaluator")
    opportunity = add_opportunity(db, coordinator)
    zero = project(db, zero_owner, "Kurgu Analitik Sıfır Puan", opportunity=opportunity, state="active")
    application = execute(db, """
        INSERT INTO applications (project_id,opportunity_id,submitted_by,submitted_at,status)
        VALUES (:id,:opp,:owner,clock_timestamp(),'submitted') RETURNING id
    """, id=zero, opp=opportunity, owner=zero_owner).scalar_one()
    execute(db, """
        INSERT INTO application_evaluations (application_id,evaluator_id,score,published_at)
        VALUES (:app,:evaluator,0,clock_timestamp())
    """, app=application, evaluator=evaluator)
    execute(db, "SELECT setval('projects_id_seq', :previous, :called)", previous=sequence.last_value, called=sequence.is_called)
    return dict(large_member=large_member, finance=finance, zero=zero, fan=fan, second=second, leader=owner, member=member, coordinator=coordinator,
                observer=observer, admin=admin, advisor=advisor, expense=expense, task=task)


def administration(db, data):
    return {
        "admin": person(db, data, "admin-owner", "admin"),
        "subject": person(db, data, "admin-subject", "student"),
        "status": person(db, data, "admin-status", "student"),
        "other": person(db, data, "admin-other", "student"),
    }


def prepare(state, database, modules):
    settings = Settings()
    require(settings.app_env == "testing" and settings.postgres_host == "db" and settings.postgres_db == database
            and fullmatch(r"researchhub_seed_rh013_[0-9a-f]{12}", database), "Expected isolated RH-020 database.")
    data = json.loads(state.read_text(encoding="utf-8"))
    require(not any(module in data for module in modules), "Expected a fresh fixture.")
    engine = build_engine(settings)
    try:
        with engine.begin() as db:
            require(db.exec_driver_sql("SELECT current_database()").scalar_one() == database, "Unexpected database.")
            require(db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == REVISION,
                    "Unexpected RH-020 migration.")
            for module in modules:
                prepare_module = {"library": library, "mentor": mentor, "analytics": analytics, "administration": administration}[module]
                data[module] = {name: str(value) for name, value in prepare_module(db, data).items()}
        state.write_text(json.dumps(data), encoding="utf-8")
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--module", choices=("library", "mentor", "analytics", "administration"), action="append", required=True)
    try:
        args = parser.parse_args()
        prepare(args.state, args.database, args.module)
    except DBAPIError as error:
        raise SystemExit(f"Isolated fixture database error ({getattr(error.orig, 'sqlstate', None)}).") from None
    except Exception as error:
        raise SystemExit(f"RH-020 fixture preparation failed ({type(error).__name__}).") from None
