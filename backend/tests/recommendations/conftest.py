from contextlib import ExitStack
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

from app.benchmark.dataset import migrate
from authentication.conftest import disposable_login_passwords  # noqa: F401 - shared isolated login fixture
from integrity.fixtures import add_project, add_user

BASE = "0022_authentication_access"
CONSENT = "0023_recommendation_consent"
HEAD = "0024_recommendation_scoring"
PREFIX = "researchhub_seed_rh019_"


def account(db, name, role="student", *, active=True):
    user = add_user(db, f"{name}@example.invalid")
    if role:
        db.execute(sa.text("""
            INSERT INTO public.user_roles (user_id, role_id)
            SELECT :user, id FROM public.roles WHERE code = :role
        """), {"user": user, "role": role})
    if not active:
        db.execute(sa.text("UPDATE public.users SET is_active = false WHERE id = :user"), {"user": user})
    return user


def actor(db, user):
    if user is not None:
        db.execute(sa.text("SELECT pg_catalog.set_config('researchhub.actor_id', :actor, true)"), {"actor": str(user)})


def topology(db):
    db.exec_driver_sql("INSERT INTO public.roles (code) VALUES ('student'), ('admin'), ('coordinator'), ('advisor')")
    people = {
        "leader": account(db, "leader"),
        "candidate": account(db, "candidate"),
        "other": account(db, "other"),
        "outsider": account(db, "outsider"),
        "admin": account(db, "admin", "admin"),
        "inactive": account(db, "inactive", active=False),
        "advisor": account(db, "advisor", "advisor"),
    }
    project = add_project(db, people["leader"], capacity=4, state="active")
    db.execute(sa.text("""
        INSERT INTO public.recommendation_profiles (user_id, availability_hours, interest_category, experience_count)
        VALUES (:user, 8, 'Computing', 3)
    """), {"user": people["candidate"]})
    return SimpleNamespace(project=project, **people)


@pytest.fixture
def recommendation_db(disposable_postgres, disposable_login_passwords):
    with disposable_postgres(PREFIX) as engine, ExitStack() as stack:
        with engine.connect() as db:
            migrate(db, BASE)
        with engine.begin() as db:
            people = topology(db)
        with engine.connect() as db:
            migrate(db, HEAD)
        restricted = {}
        for name, password in disposable_login_passwords.items():
            runtime = sa.create_engine(
                engine.url.set(username=name, password=password), hide_parameters=True,
                connect_args={"connect_timeout": 5, "options": "-c statement_timeout=10000 -c lock_timeout=5000"},
            )
            stack.callback(runtime.dispose)
            restricted[name] = runtime
        yield SimpleNamespace(owner=engine, app=restricted["rh_app"], reader=restricted["rh_credential_reader"], people=people)
