from alembic import command
from alembic.config import Config

from app.benchmark.dataset import ALEMBIC
from authorization.conftest import actor, migrate
from integrity.fixtures import add_user
from masking_audit.audit_fixtures import committed_events
from masking_audit.conftest import privacy_database  # noqa: F401

PREVIOUS = "0026_team_builder_context"
HEAD = "0027_library_resource_commands"
AUDIT = "SELECT * FROM public.audit_logs ORDER BY id"
CONSENT = "SELECT * FROM rh_private.recommendation_consent_events ORDER BY id"
INDEX = "SELECT pg_get_indexdef('public.ux_research_resources_project_doi_normalized'::regclass)"


def test_forward_migration_preserves_legacy_resources_audit_and_consent(privacy_database):
    engine, manifest = privacy_database
    with engine.connect() as db:
        migrate(db, PREVIOUS)
    assert len(committed_events(engine, manifest)) == 5
    with engine.begin() as db:
        student = add_user(db, "legacy-consent@example.invalid")
        db.exec_driver_sql("""
            INSERT INTO public.user_roles (user_id, role_id)
            SELECT %s, id FROM public.roles WHERE code = 'student'
        """, (student,))
        actor(db, student)
        assert db.exec_driver_sql("SELECT rh_team.grant_recommendation_consent(1)").scalar_one() is True
        assert db.exec_driver_sql("SELECT rh_team.withdraw_recommendation_consent()").scalar_one() is True
        db.exec_driver_sql("RESET ROLE")
        # A locator accepted by the old schema must stay untouched by the forward DDL.
        db.exec_driver_sql("""
            INSERT INTO public.research_resources (project_id, created_by, title, url)
            SELECT id, created_by, 'Legacy', 'ftp://example.invalid/legacy'
            FROM public.projects ORDER BY id LIMIT 1
        """)
        old_resources = db.exec_driver_sql("""
            SELECT to_jsonb(r) FROM public.research_resources r ORDER BY id
        """).scalars().all()
        old_audit = db.exec_driver_sql(AUDIT).all()
        old_consent = db.exec_driver_sql(CONSENT).all()
        index_definition = db.exec_driver_sql(INDEX).scalar_one()
        assert len(old_audit) == 5 and len(old_consent) == 2
    with engine.connect() as db:
        migrate(db, HEAD)
        assert db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == HEAD
        assert db.exec_driver_sql("""
            SELECT to_jsonb(r) - 'edit_version' FROM public.research_resources r ORDER BY id
        """).scalars().all() == old_resources
        assert db.exec_driver_sql("""
            SELECT DISTINCT edit_version FROM public.research_resources
        """).scalars().all() == [1]
        assert db.exec_driver_sql(AUDIT).all() == old_audit
        assert db.exec_driver_sql(CONSENT).all() == old_consent
        assert db.exec_driver_sql(INDEX).scalar_one() == index_definition
        db.rollback()
        migrate(db, "head")
        config = Config(str(ALEMBIC))
        config.attributes["connection"] = db
        command.check(config)
    print(f"RH020_MIGRATION previous={PREVIOUS} head={HEAD} resources={len(old_resources)} "
          "business_audit=5 consent=2 index=unchanged latest_head_drift=0")
