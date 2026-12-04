from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

from app.benchmark.dataset import migrate
from authentication.conftest import disposable_login_passwords  # noqa: F401
from integrity.fixtures import LATER, add_member, add_project, add_user, execute, expect_error, reject
from integrity.test_concurrency import bounded_writer, observe_blocker
from recommendations.conftest import actor

CREATE = "CALL public.sp_create_research_resource(:project, :title, :doi, :url, :notes, NULL, NULL)"
EDIT = "CALL public.sp_edit_research_resource(:project, :resource, :version, :title, :url, :notes, NULL)"
RESOURCES = "SELECT id, project_id, created_by, title, doi, url, notes, edit_version FROM public.research_resources"
EVENTS = "SELECT actor_id, action, entity_type, entity_id, old_data, new_data FROM public.audit_logs ORDER BY id"
DOI = " 10.1234/Original "
URL = "https://example.invalid/reference?item=1#page"
NOTES = "Private fixture notes"


@pytest.fixture
def library(disposable_postgres, disposable_login_passwords):
    with disposable_postgres("rh020_library_") as engine:
        with engine.connect() as db:
            migrate(db, "head")
        with engine.begin() as db:
            leader, peer, outsider, inactive = (
                add_user(db, f"{name}@example.invalid") for name in ("leader", "peer", "outsider", "inactive")
            )
            project = add_project(db, leader, state="active")
            other = add_project(db, leader, state="active")
            planning = add_project(db, leader)
            archived = add_project(db, leader, state="active")
            execute(db, "UPDATE public.projects SET status = 'archived' WHERE id = :project", project=archived)
            inactive_project = add_project(db, inactive, state="active")
            execute(db, "UPDATE public.users SET is_active = false WHERE id = :user", user=inactive)
            add_member(db, project, peer)
            add_member(db, project, outsider, ended=LATER)
        runtime = sa.create_engine(engine.url.set(
            username="rh_app", password=disposable_login_passwords["rh_app"],
        ), hide_parameters=True, connect_args={
            "connect_timeout": 5, "options": "-c statement_timeout=10000 -c lock_timeout=8000",
        })
        try:
            yield SimpleNamespace(
                owner=engine, app=runtime, leader=leader, peer=peer, outsider=outsider,
                inactive=inactive, project=project, other=other, planning=planning,
                archived=archived, inactive_project=inactive_project,
            )
        finally:
            runtime.dispose()


def create_args(project, **fields):
    return dict(project=project, title="Fixture source", doi=DOI, url=None, notes=NOTES) | fields


def edit_args(project, resource, **fields):
    return dict(project=project, resource=resource, version=1, title="Edited", url=URL, notes=None) | fields


def create(library):
    with library.app.begin() as db:
        actor(db, library.leader)
        resource, version = execute(db, CREATE, **create_args(library.project)).one()
        assert version == 1
        return resource


def test_leader_creates_and_edits_with_minimal_audit(library):
    resource = create(library)
    with library.app.begin() as db:
        assert db.exec_driver_sql("SELECT session_user, current_user").one() == ("rh_app", "rh_app")
        actor(db, library.leader)
        assert execute(db, EDIT, **edit_args(library.project, resource)).scalar_one() == 2
    with library.owner.connect() as db:
        assert db.exec_driver_sql(RESOURCES).one() == (
            resource, library.project, library.leader, "Edited", DOI, URL, None, 2,
        )
        assert db.exec_driver_sql(EVENTS).all() == [
            (library.leader, action, "research_resource", resource, None,
             {"project_id": library.project, "edit_version": version})
            for action, version in (("research_resource_created", 1), ("research_resource_edited", 2))
        ]


def test_nonleaders_and_inactive_projects_or_accounts_are_denied(library):
    resource = create(library)
    for identity, project in (
        (None, library.project), (library.peer, library.project), (library.outsider, library.project),
        (library.inactive, library.inactive_project), (library.leader, library.planning),
        (library.leader, library.archived), (library.leader, library.other),
        (library.leader, 9_000_000),
    ):
        with library.app.begin() as db:
            actor(db, identity)
            if project != library.other:
                reject(db, "42501", None, CREATE, **create_args(project))
            reject(db, "42501", None, EDIT, **edit_args(project, resource))
    with library.owner.connect() as db:
        assert len(db.exec_driver_sql(RESOURCES).all()) == len(db.exec_driver_sql(EVENTS).all()) == 1


def test_current_leader_can_edit_without_inheriting_creator_identity(library):
    resource = create(library)
    with library.owner.begin() as db:
        execute(db, """
            UPDATE public.project_members SET member_role = 'member'
            WHERE project_id = :project AND user_id = :leader
        """, project=library.project, leader=library.leader)
        execute(db, """
            UPDATE public.project_members SET member_role = 'leader'
            WHERE project_id = :project AND user_id = :peer
        """, project=library.project, peer=library.peer)
    with library.app.begin() as db:
        actor(db, library.leader)
        reject(db, "42501", None, EDIT, **edit_args(library.project, resource))
        actor(db, library.peer)
        assert execute(db, EDIT, **edit_args(library.project, resource)).scalar_one() == 2
    with library.owner.connect() as db:
        assert db.exec_driver_sql(RESOURCES).one().created_by == library.leader
        assert db.exec_driver_sql(EVENTS).all()[-1].actor_id == library.peer


def test_database_guards_resource_project_creator_and_original_doi(library):
    resource = create(library)
    with library.owner.begin() as db:
        for assignment in ("id = DEFAULT", "project_id = :other", "created_by = :peer", "doi = btrim(doi)"):
            reject(db, "P2001", "rh020_resource_identity",
                   f"UPDATE public.research_resources SET {assignment} WHERE id = :id",
                   other=library.other, peer=library.peer, id=resource)
        assert db.exec_driver_sql(RESOURCES).one() == (
            resource, library.project, library.leader, "Fixture source", DOI, None, NOTES, 1,
        )


def test_doi_uniqueness_is_normalized_per_project(library):
    first = create(library)
    variant = "10.1234/original"
    with library.app.begin() as db:
        actor(db, library.leader)
        reject(db, "23505", "ux_research_resources_project_doi_normalized", CREATE,
               **create_args(library.project, doi=variant, url=URL))
        second = execute(db, CREATE, **create_args(library.other, doi=variant, url=URL)).one()
    with library.owner.connect() as db:
        assert db.exec_driver_sql(RESOURCES + " ORDER BY id").all() == [
            (first, library.project, library.leader, "Fixture source", DOI, None, NOTES, 1),
            (second.resource_id, library.other, library.leader, "Fixture source", variant, URL, NOTES, 1),
        ]


def test_valid_url_only_resources_and_literal_http_authorities(library):
    urls = (URL, "HTTP://example.invalid:8080/second", "https://[2001:db8::1]/third")
    with library.app.begin() as db:
        actor(db, library.leader)
        for url in urls:
            assert execute(db, CREATE, **create_args(library.project, doi=None, url=url)).one().edit_version == 1
    with library.owner.connect() as db:
        assert [(r.doi, r.url) for r in db.exec_driver_sql(RESOURCES + " ORDER BY id")] == [
            (None, url) for url in urls
        ]


def test_rejects_invalid_locators_on_create_and_edit(library):
    with library.app.begin() as db:
        actor(db, library.leader)
        resource, _ = execute(db, CREATE, **create_args(library.project, doi=None, url=URL)).one()
        for url in (
            None, "", "javascript:alert(1)", "data:text/plain,test", "file:///path", "//example.invalid",
            "https://", "https://user:password@example.invalid/", "https://user@example.invalid/",
            "https://user%40example.invalid/", "https://example.invalid\\@other.invalid/",
            "https://example.invalid/\t", "https://example.invalid/\r\n", "https://example.invalid/\u0085",
            "https://example.invalid/%0A", "https://example.invalid:65536/", "https://[2001:::1]/",
        ):
            reject(db, "22023", None, CREATE, **create_args(library.project, doi=None, url=url))
            reject(db, "22023", None, EDIT, **edit_args(library.project, resource, url=url))
        for doi in ("", "  ", "10.1234/\tresource", "10.1234/\u007fresource"):
            reject(db, "22023", None, CREATE, **create_args(library.project, doi=doi, url=URL))
        reject(db, "22023", None, CREATE, **create_args(library.project, url="ftp://example.invalid"))
    with library.owner.connect() as db:
        assert db.exec_driver_sql(RESOURCES).one().edit_version == 1
        assert len(db.exec_driver_sql(EVENTS).all()) == 1


def overlap(library, first, second, sqlstate, constraint):
    second_pid = Queue(maxsize=1)

    def contend():
        with expect_error(sqlstate, constraint), library.app.begin() as db:
            second_pid.put(bounded_writer(db))
            actor(db, library.leader)
            second(db)

    with ThreadPoolExecutor(max_workers=1) as executor:
        with library.owner.connect() as observer, library.app.begin() as db:
            first_pid = bounded_writer(db)
            actor(db, library.leader)
            first(db)
            contender = executor.submit(contend)
            blocked = second_pid.get(timeout=5)
            assert blocked != first_pid
            assert first_pid in observe_blocker(observer, first_pid, blocked, contender)
        contender.result(timeout=10)


def test_concurrent_normalized_duplicate_commits_one_resource_and_event(library):
    overlap(library,
            lambda db: execute(db, CREATE, **create_args(library.project)).one(),
            lambda db: execute(db, CREATE, **create_args(library.project, doi=DOI.strip().lower())).one(),
            "23505", "ux_research_resources_project_doi_normalized")
    with library.owner.connect() as db:
        assert db.exec_driver_sql(RESOURCES).one().doi == DOI
        assert db.exec_driver_sql(EVENTS).one().action == "research_resource_created"
    print("RH020_RACE duplicate overlap=pg_blocking_pids committed=1 rejected=23505 resources=1 audit=1")


def test_concurrent_stale_edit_cannot_overwrite_first_commit(library):
    resource = create(library)
    overlap(library,
            lambda db: execute(db, EDIT, **edit_args(library.project, resource)).scalar_one(),
            lambda db: execute(db, EDIT, **edit_args(library.project, resource, title="Stale")).scalar_one(),
            "P2001", "rh020_stale_resource")
    with library.owner.connect() as db:
        row = db.exec_driver_sql(RESOURCES).one()
        assert (row.title, row.edit_version) == ("Edited", 2)
        assert [event.new_data["edit_version"] for event in db.exec_driver_sql(EVENTS)] == [1, 2]
    print("RH020_RACE edit overlap=pg_blocking_pids committed=1 stale=P2001 final_version=2 edit_audit=1")


def test_resource_and_audit_rollback_together_on_caller_or_validator_failure(library):
    resource = create(library)
    with library.app.connect() as db:
        actor(db, library.leader)
        execute(db, EDIT, **edit_args(library.project, resource))
        execute(db, CREATE, **create_args(library.project, doi=None, url=URL))
        db.rollback()
    with library.owner.begin() as db:
        db.exec_driver_sql("""
            CREATE FUNCTION public.fixture_invalid_library_audit() RETURNS trigger
            LANGUAGE plpgsql AS $fixture$
            BEGIN
                NEW.new_data := NEW.new_data || '{"fixture_marker": true}'::jsonb;
                RETURN NEW;
            END
            $fixture$;
            CREATE TRIGGER fixture_invalid_library_audit BEFORE INSERT ON public.audit_logs
            FOR EACH ROW EXECUTE FUNCTION public.fixture_invalid_library_audit()
        """)
    with library.app.begin() as db:
        actor(db, library.leader)
        reject(db, "23514", "rh020_resource_audit", EDIT, **edit_args(library.project, resource))
        reject(db, "23514", "rh020_resource_audit", CREATE, **create_args(library.project, doi=None, url=URL))
    with library.owner.connect() as db:
        row = db.exec_driver_sql(RESOURCES).one()
        assert (row.id, row.title, row.edit_version) == (resource, "Fixture source", 1)
        assert db.exec_driver_sql(EVENTS).one().action == "research_resource_created"
    print("RH020_ATOMIC caller_rollback=true audit_validation=23514 resource_delta=0 audit_delta=0")


def test_restricted_roles_have_command_only_write_access(library):
    with library.app.begin() as db:
        actor(db, library.leader)
        for statement in (
            "INSERT INTO public.research_resources (project_id, title) VALUES (1, 'fixture')",
            "UPDATE public.research_resources SET title = 'fixture'",
            "DELETE FROM public.research_resources",
            "INSERT INTO public.audit_logs (action) VALUES ('research_resource_created')",
            "SET ROLE rh_command", "SET ROLE rh_owner",
            "SELECT rh_private.library_lock_project(1)",
        ):
            reject(db, "42501", None, statement)
    with library.owner.connect() as db:
        assert db.exec_driver_sql("""
            SELECT relrowsecurity, relforcerowsecurity FROM pg_catalog.pg_class
            WHERE oid = 'public.research_resources'::regclass
        """).one() == (True, True)
        assert db.exec_driver_sql("""
            SELECT rolcanlogin, rolbypassrls FROM pg_catalog.pg_roles WHERE rolname = 'rh_command'
        """).one() == (False, False)
        assert db.exec_driver_sql("""
            SELECT role, proname
            FROM unnest(ARRAY['rh_app', 'rh_observer', 'rh_credential_reader']) AS role
            JOIN pg_catalog.pg_proc p ON p.proname IN ('sp_create_research_resource', 'sp_edit_research_resource')
            WHERE has_function_privilege(role, p.oid, 'EXECUTE')
            ORDER BY proname
        """).all() == [
            ("rh_app", "sp_create_research_resource"), ("rh_app", "sp_edit_research_resource"),
        ]
        assert db.exec_driver_sql("""
            SELECT privilege
            FROM unnest(ARRAY['INSERT', 'UPDATE', 'DELETE']) AS privilege
            WHERE has_table_privilege('rh_app', 'public.research_resources', privilege)
               OR CASE WHEN privilege <> 'DELETE' THEN
                    has_any_column_privilege('rh_app', 'public.research_resources', privilege) ELSE false END
        """).all() == []
        assert db.exec_driver_sql("""
            SELECT attname FROM pg_catalog.pg_attribute
            WHERE attrelid = 'public.research_resources'::regclass AND attnum > 0
              AND has_column_privilege('rh_command', attrelid, attname, 'UPDATE')
            ORDER BY attname
        """).scalars().all() == ["notes", "title", "url"]
