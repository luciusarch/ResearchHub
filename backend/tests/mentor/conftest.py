"""Exercise mentor commands with the existing disposable PostgreSQL and LOGIN fixtures."""

from contextlib import ExitStack
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

from app.benchmark.dataset import migrate
from authentication.conftest import disposable_login_passwords  # noqa: F401
from integrity.fixtures import LATER, add_advisor, add_member, add_opportunity, add_project, add_user, execute


@pytest.fixture
def mentor(disposable_postgres, disposable_login_passwords):
    with disposable_postgres("rh020_mentor_") as engine, ExitStack() as stack:
        with engine.connect() as db:
            migrate(db, "head")
        with engine.begin() as db:
            db.exec_driver_sql("INSERT INTO public.roles (code) VALUES ('advisor'), ('student'), ('admin'), ('coordinator')")
            people = {}
            for name, role in (
                ("advisor", "advisor"), ("other_advisor", "advisor"), ("unassigned", "advisor"),
                ("inactive", "advisor"), ("former", "advisor"), ("leader", "student"),
                ("member", "student"), ("outsider", "student"), ("admin", "admin"), ("coordinator", "coordinator"),
            ):
                people[name] = add_user(db, f"{name}@example.invalid")
                execute(db, """
                    INSERT INTO public.user_roles (user_id, role_id)
                    SELECT :user_id, id FROM public.roles WHERE code = :role
                """, user_id=people[name], role=role)
            opportunity = add_opportunity(db, people["coordinator"])
            project = add_project(db, people["leader"], opportunity=opportunity, state="active")
            other_project = add_project(db, people["leader"], state="active")
            add_member(db, project, people["member"])
            add_member(db, project, people["outsider"], ended=LATER)
            for name in ("advisor", "other_advisor", "inactive"):
                add_advisor(db, project, people[name])
            add_advisor(db, project, people["former"], ended=LATER)
            add_advisor(db, other_project, people["other_advisor"])
            execute(db, "UPDATE public.users SET is_active = false WHERE id = :id", id=people["inactive"])
            # Deliberate assignments without the advisor system role prove role and assignment are both required.
            for name in ("member", "admin", "coordinator"):
                add_advisor(db, project, people[name])
        restricted = {}
        for role, password in disposable_login_passwords.items():
            runtime = sa.create_engine(engine.url.set(username=role, password=password), hide_parameters=True,
                                       connect_args={"connect_timeout": 5,
                                                     "options": "-c statement_timeout=10000 -c lock_timeout=8000"})
            stack.callback(runtime.dispose)
            restricted[role] = runtime
        yield SimpleNamespace(owner=engine, app=restricted["rh_app"], reader=restricted["rh_credential_reader"],
                              project=project, other_project=other_project, **people)
