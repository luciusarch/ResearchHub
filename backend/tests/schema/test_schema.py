from datetime import datetime, timezone

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.schema import CreateIndex, CreateTable

from app.db import models
from app.db.session import Base
from .conftest import migration_config

HEAD = "0027_library_resource_commands"
RH003_HEAD = "0008_currency_codes"
BOOTSTRAP = "0001_bootstrap"
DOMAIN_TABLES = set("""
    roles users user_roles skills user_skills recommendation_profiles
    opportunities projects project_members project_skills project_advisors
    milestones tasks research_resources mentor_sessions budgets expenses
    applications application_evaluations audit_logs
""".split())
COMPOSITE_KEYS = {
    "user_roles": ("user_id", "role_id"),
    "user_skills": ("user_id", "skill_id"),
    "project_members": ("project_id", "user_id"),
    "project_skills": ("project_id", "skill_id"),
    "project_advisors": ("project_id", "advisor_id"),
    "application_evaluations": ("application_id", "evaluator_id"),
}
NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
LATER = datetime(2026, 2, 1, tzinfo=timezone.utc)


def revision(connection):
    return MigrationContext.configure(connection).get_current_revision()


def test_fresh_install_and_downgrade_round_trip(schema_engine):
    with schema_engine.connect() as connection:
        config = migration_config(connection)
        assert revision(connection) is None
        connection.rollback()
        assert ScriptDirectory.from_config(config).get_heads() == [HEAD]
        command.upgrade(config, "head")
        assert revision(connection) == HEAD
        assert set(sa.inspect(connection).get_table_names()) == DOMAIN_TABLES | {"alembic_version"}
        connection.rollback()

        command.downgrade(config, "base")
        assert revision(connection) is None
        assert sa.inspect(connection).get_table_names() == ["alembic_version"]
        connection.rollback()

        command.upgrade(config, BOOTSTRAP)
        assert revision(connection) == BOOTSTRAP
        assert sa.inspect(connection).get_table_names() == ["alembic_version"]
        connection.rollback()
        command.upgrade(config, RH003_HEAD)
        assert revision(connection) == RH003_HEAD
        assert set(sa.inspect(connection).get_table_names()) == DOMAIN_TABLES | {"alembic_version"}
        connection.rollback()
        command.upgrade(config, "head")
        assert revision(connection) == HEAD
        assert set(sa.inspect(connection).get_table_names()) == DOMAIN_TABLES | {"alembic_version"}
        connection.rollback()
        command.downgrade(config, RH003_HEAD)
        assert revision(connection) == RH003_HEAD
        assert set(sa.inspect(connection).get_table_names()) == DOMAIN_TABLES | {"alembic_version"}


@pytest.fixture(scope="module")
def migrated_engine(schema_engine):
    with schema_engine.connect() as connection:
        command.upgrade(migration_config(connection), RH003_HEAD)
    return schema_engine


def test_schema_catalog_matches_model_contract(migrated_engine):
    with migrated_engine.connect() as connection:
        # The baseline behavior fixtures stay on RH-003. Compare the complete
        # model with the latest schema in a transaction that rolls back its DDL.
        with connection.begin():
            command.upgrade(migration_config(connection), "head")
            assert_model_catalog(connection)
            connection.rollback()


def assert_model_catalog(connection):
    inspection = sa.inspect(connection)
    assert set(Base.metadata.tables) == DOMAIN_TABLES
    assert set(inspection.get_table_names()) == DOMAIN_TABLES | {"alembic_version"}
    for name, table in Base.metadata.tables.items():
        expected_pk = COMPOSITE_KEYS.get(
            name, ("user_id",) if name == "recommendation_profiles" else ("id",)
        )
        primary_key = inspection.get_pk_constraint(name)
        assert primary_key["name"] == f"pk_{name}"
        assert tuple(primary_key["constrained_columns"]) == expected_pk

        actual_fks = sorted(
            (fk["name"], tuple(fk["constrained_columns"]), fk["referred_table"],
             tuple(fk["referred_columns"]), fk["options"])
            for fk in inspection.get_foreign_keys(name)
        )
        expected_fks = sorted(
            (fk.name, tuple(fk.column_keys), fk.referred_table.name,
             tuple(element.column.name for element in fk.elements), {"ondelete": "RESTRICT"})
            for fk in table.foreign_key_constraints
        )
        assert actual_fks == expected_fks, name
        assert {
            (item["name"], tuple(item["column_names"]))
            for item in inspection.get_unique_constraints(name)
        } == {
            (item.name, tuple(item.columns.keys()))
            for item in table.constraints if isinstance(item, sa.UniqueConstraint)
        }, name
        columns = inspection.get_columns(name)
        assert [item["name"] for item in columns] == list(table.columns.keys())
        for actual, expected in zip(columns, table.columns, strict=True):
            assert actual["nullable"] == expected.nullable, (name, expected.name)
            assert actual["type"].compile(dialect=connection.dialect) == expected.type.compile(
                dialect=connection.dialect
            ), (name, expected.name)
            if expected.name == "id":
                assert actual["identity"]["always"] is True
            else:
                assert "identity" not in actual
                default = str(expected.server_default.arg) if expected.server_default else None
                assert actual["default"] == default

    command.check(migration_config(connection))
    assert_check_and_index_definitions(connection)


def check_definitions(connection, relation):
    return dict(connection.execute(sa.text("""
        SELECT conname, pg_get_constraintdef(oid)
        FROM pg_catalog.pg_constraint
        WHERE conrelid = CAST(:relation AS regclass) AND contype = 'c'
    """), {"relation": relation}).tuples().all())


def standalone_index_definitions(connection, relation):
    return {
        name: (unique, method, keys, predicate, nulls_not_distinct)
        for name, unique, method, keys, predicate, nulls_not_distinct in connection.execute(
            sa.text("""
                SELECT i.relname, x.indisunique, m.amname,
                       ARRAY(SELECT pg_get_indexdef(x.indexrelid, n, false)
                             FROM generate_series(1, x.indnatts) AS n ORDER BY n),
                       pg_get_expr(x.indpred, x.indrelid), x.indnullsnotdistinct
                FROM pg_catalog.pg_index AS x
                JOIN pg_catalog.pg_class AS i ON i.oid = x.indexrelid
                JOIN pg_catalog.pg_am AS m ON m.oid = i.relam
                WHERE x.indrelid = CAST(:relation AS regclass)
                  AND NOT EXISTS (
                      SELECT 1 FROM pg_catalog.pg_constraint AS c
                      WHERE c.conindid = x.indexrelid AND c.conrelid = x.indrelid
                  )
            """), {"relation": relation}
        )
    }


def assert_check_and_index_definitions(connection):
    for table in Base.metadata.tables.values():
        checks = [
            sa.CheckConstraint(item.sqltext, name=item.name)
            for item in table.constraints if isinstance(item, sa.CheckConstraint)
        ]
        if not checks and not table.indexes:
            assert check_definitions(connection, f"public.{table.name}") == {}
            assert standalone_index_definitions(connection, f"public.{table.name}") == {}
            continue

        # Let PostgreSQL parse and canonicalize the model expressions on
        # empty temporary tables. No application tables are created here.
        temporary = sa.Table(
            f"metadata_{table.name}", sa.MetaData(),
            *(sa.Column(column.name, column.type) for column in table.columns),
            *checks, schema="pg_temp", prefixes=["TEMPORARY"],
        )
        connection.execute(CreateTable(temporary))
        for index in table.indexes:
            expressions = [
                temporary.c[expression.name] if isinstance(expression, sa.Column) else expression
                for expression in index.expressions
            ]
            expected = sa.Index(index.name, *expressions, unique=index.unique, **index.dialect_kwargs)
            if expected.table is None:
                temporary.append_constraint(expected)
            connection.execute(CreateIndex(expected))
        assert check_definitions(connection, f"public.{table.name}") == check_definitions(
            connection, temporary.fullname
        ), table.name
        assert standalone_index_definitions(
            connection, f"public.{table.name}"
        ) == standalone_index_definitions(connection, temporary.fullname), table.name


@pytest.fixture
def db(migrated_engine):
    with migrated_engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()


def insert(db, model, **values):
    table = model.__table__
    return db.execute(sa.insert(table).values(**values).returning(*table.primary_key)).scalar_one()


def reject(db, model, sqlstate, constraint, **values):
    with pytest.raises(sa.exc.IntegrityError) as failure, db.begin_nested():
        insert(db, model, **values)
    assert failure.value.orig.sqlstate == sqlstate
    assert failure.value.orig.diag.constraint_name == constraint


def user(db, email):
    return insert(db, models.identity.User, email=email, display_name="Fixture",
                  password_hash="fixture-not-a-password-hash", is_active=True, created_at=NOW)


@pytest.fixture
def sample(db):
    owner = user(db, "owner@example.invalid")
    peer = user(db, "peer@example.invalid")
    role = insert(db, models.identity.Role, code="fixture_role")
    skill = insert(db, models.identity.Skill, code="fixture_skill", label="Fixture skill")

    def opportunity(title):
        return insert(db, models.projects.Opportunity, coordinator_id=owner, title=title,
                      organizer="Fixture organizer", category="fixture", eligibility_text="Fixture",
                      opens_at=NOW, closes_at=LATER, status="open", max_team_size=4)

    def project(opportunity_id, independent_team_limit=None):
        return insert(db, models.projects.Project, opportunity_id=opportunity_id, created_by=owner,
                      title="Fixture project", summary="Fixture", starts_at=NOW, status="planning",
                      independent_team_limit=independent_team_limit, created_at=NOW)

    call, other_call = opportunity("First"), opportunity("Second")
    linked, independent = project(call), project(None, 3)
    milestone = insert(db, models.project_work.Milestone, project_id=linked, title="Fixture milestone",
                       due_at=LATER, status="open")
    insert(db, models.assignments.ProjectMember, project_id=linked, user_id=owner,
           member_role="member", joined_at=NOW, ended_at=LATER)
    return owner, peer, role, skill, call, other_call, linked, independent, milestone


def test_identity_and_skill_constraints(db, sample):
    owner, _, role, skill, *_ = sample
    link = dict(user_id=owner, role_id=role)
    assert insert(db, models.identity.UserRole, **link) == owner
    reject(db, models.identity.UserRole, "23505", "pk_user_roles", **link)
    reject(db, models.identity.UserRole, "23503", "fk_user_roles_role_id_roles",
           user_id=owner, role_id=-1)
    reject(db, models.identity.User, "23505", "ux_users_email_normalized",
           email=" OWNER@EXAMPLE.INVALID ", display_name="Fixture",
           password_hash="fixture", is_active=True, created_at=NOW)
    reject(db, models.identity.UserSkill, "23514", "ck_user_skills_proficiency",
           user_id=owner, skill_id=skill, proficiency=6)


def test_task_and_advisor_scope(db, sample):
    owner, peer, _, _, _, _, linked, independent, milestone = sample
    task = dict(title="Fixture task", priority="normal", status="todo", updated_at=NOW)
    reject(db, models.project_work.Task, "23503", "fk_tasks_project_id_milestone_id_milestones",
           project_id=independent, milestone_id=milestone, **task)
    reject(db, models.project_work.Task, "23503", "fk_tasks_project_id_assignee_id_project_members",
           project_id=independent, assignee_id=owner, **task)
    insert(db, models.project_work.Task, project_id=linked, milestone_id=milestone, assignee_id=owner, **task)
    insert(db, models.project_work.Task, project_id=independent, **task)

    insert(db, models.assignments.ProjectAdvisor, project_id=linked, advisor_id=peer, assigned_at=NOW)
    session = dict(advisor_id=peer, scheduled_at=LATER, status="scheduled")
    insert(db, models.project_work.MentorSession, project_id=linked, **session)
    reject(db, models.project_work.MentorSession, "23503",
           "fk_mentor_sessions_project_id_advisor_id_project_advisors", project_id=independent, **session)


def test_application_and_evaluation_constraints(db, sample):
    owner, peer, _, _, call, other_call, linked, independent, _ = sample
    application = dict(submitted_by=owner, submitted_at=NOW, status="submitted")
    model = models.records.Application
    fk = "fk_applications_project_id_opportunity_id_projects"
    reject(db, model, "23503", fk, project_id=linked, opportunity_id=other_call, **application)
    reject(db, model, "23503", fk, project_id=independent, opportunity_id=call, **application)
    pair = dict(project_id=linked, opportunity_id=call)
    application_id = insert(db, model, **pair, **application)
    reject(db, model, "23505", "uq_applications_project_id_opportunity_id", **pair, **application)
    evaluation = dict(application_id=application_id, evaluator_id=peer)
    model = models.records.ApplicationEvaluation
    reject(db, model, "23514", "ck_application_evaluations_score", score=101, **evaluation)
    reject(db, model, "23514", "ck_application_evaluations_publication", published_at=LATER, **evaluation)
    insert(db, model, score=100, published_at=LATER, **evaluation)


def test_finance_constraints(db, sample):
    owner, peer, _, _, _, _, linked, *_ = sample
    budget = dict(project_id=linked, allocated_amount=100, currency="TRY")
    reject(db, models.records.Budget, "23514", "ck_budgets_currency_iso4217",
           **(budget | {"currency": "ZZZ"}))
    budget_id = insert(db, models.records.Budget, **budget)
    reject(db, models.records.Budget, "23505", "uq_budgets_project_id", **budget)
    expense = dict(budget_id=budget_id, category="fixture", requester_id=owner, submitted_at=NOW)
    model = models.records.Expense
    reject(db, model, "23514", "ck_expenses_amount", amount=-1, status="pending", **expense)
    reject(db, model, "23514", "ck_expenses_amount", amount="NaN", status="pending", **expense)
    reject(db, model, "23514", "ck_expenses_decision_pair",
           amount=1, status="approved", decided_by=peer, **expense)
    insert(db, model, amount=1, status="approved", decided_by=peer, decided_at=LATER, **expense)


def test_resource_locators(db, sample):
    owner, _, _, _, _, _, linked, independent, _ = sample
    resource = dict(title="Fixture resource", created_by=owner)
    model = models.project_work.ResearchResource
    insert(db, model, project_id=linked, url="https://example.invalid/one", **resource)
    insert(db, model, project_id=linked, url="https://example.invalid/two", **resource)
    insert(db, model, project_id=linked, doi="10.0000/fixture", **resource)
    insert(db, model, project_id=independent, doi="10.0000/fixture", **resource)
    reject(db, model, "23505", "ux_research_resources_project_doi_normalized",
           project_id=linked, doi=" 10.0000/FIXTURE ", **resource)
    reject(db, model, "23514", "ck_research_resources_locator", project_id=linked, **resource)
