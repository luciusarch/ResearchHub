import pytest

from authorization.conftest import actor, migrate
from authorization.test_boundaries import deny
from procedures.fixtures import execute
from .conftest import RH009_HEAD

VIEW = "public.v_masked_student_profiles"


@pytest.fixture
def profiles(privacy_dataset):
    engine, _ = privacy_dataset
    with engine.begin() as db:
        def user(label, roles, *, active=True, contact=True):
            identity = execute(db, """
                INSERT INTO public.users (email, phone, display_name, password_hash, is_active, created_at)
                VALUES (:email, :phone, :label, 'synthetic-fixture-hash', :active, statement_timestamp())
                RETURNING id
            """, email=label + "@example.invalid", phone="555 123-45-42" if contact else None,
                label=label, active=active).scalar_one()
            for role in roles:
                execute(db, "INSERT INTO public.user_roles SELECT :uid, id FROM public.roles WHERE code=:role",
                        uid=identity, role=role)
            return identity

        users = {
            "leader": user("rh010-lead", ["student"]),
            "peer": user("rh010-peer", ["student", "evaluator"]),
            "inactive": user("rh010-inactive", ["student"], active=False),
            "ended": user("rh010-ended", ["student"]),
            "outside": user("rh010-outside", ["student"], contact=False),
            "advisor": user("rh010-advisor", ["advisor"]),
            "coordinator": user("rh010-coordinator", ["coordinator"]),
            "admin": user("rh010-admin", ["admin"]),
            "planning": user("rh010-planning", ["student"]),
        }
        opportunity = execute(db, """
            INSERT INTO public.opportunities (coordinator_id,title,organizer,category,eligibility_text,opens_at,
                                              closes_at,status,max_team_size)
            VALUES (:coordinator,'RH010 synthetic opportunity','Fixture','test','Fixture',
                    statement_timestamp(), statement_timestamp() + interval '1 day','open',8) RETURNING id
        """, coordinator=users["coordinator"]).scalar_one()
        for index, status in enumerate(("active", "active", "planning")):
            project = execute(db, """
                INSERT INTO public.projects(opportunity_id,created_by,title,summary,starts_at,status,created_at)
                VALUES (:opportunity,:lead,:title,'Synthetic',statement_timestamp(),:status,statement_timestamp()) RETURNING id
            """, opportunity=opportunity, lead=users["leader"], title=f"RH010 privacy scope {index}", status=status).scalar_one()
            memberships = ("leader", "peer", "inactive", "ended") if index == 0 else (
                ("leader", "peer") if index == 1 else ("leader", "planning")
            )
            for name in memberships:
                execute(db, """
                    INSERT INTO public.project_members(project_id,user_id,member_role,joined_at,ended_at)
                    VALUES (:p,:u,:role,statement_timestamp() - interval '2 days',
                            CASE WHEN :history THEN statement_timestamp() - interval '1 day' END)
                """, p=project, u=users[name], role="leader" if name == "leader" else "member", history=name == "ended")
            if index == 0:
                execute(db, """
                    INSERT INTO public.project_advisors(project_id,advisor_id,assigned_at)
                    VALUES (:project,:advisor,statement_timestamp() - interval '1 day')
                """, project=project, advisor=users["advisor"])
                users["project"] = project
    return engine, users


def projection(db):
    return db.exec_driver_sql(f"SELECT user_id FROM {VIEW} ORDER BY user_id").scalars().all()


def test_visible_students_exact_scope_and_revoked_assignment(profiles):
    engine, u = profiles
    eligible = sorted((u["leader"], u["peer"]))
    cases = (
        (u["leader"], eligible), (u["peer"], eligible), (u["advisor"], eligible),
        (u["coordinator"], eligible), (u["outside"], [u["outside"]]),
        (u["ended"], [u["ended"]]), (u["inactive"], []), (u["admin"], []),
        (None, []), ("001", []),
    )
    for identity, expected in cases:
        with engine.begin() as db:
            actor(db, identity)
            assert projection(db) == expected
            print(f"PROFILE actor={identity!r} visible={expected}")
    with engine.begin() as db:
        actor(db, u["outside"])
        assert db.exec_driver_sql(f"SELECT masked_phone FROM {VIEW}").scalar_one() is None
    with engine.begin() as db:
        execute(db, "UPDATE public.project_advisors SET ended_at=clock_timestamp() WHERE project_id=:p",
                p=u["project"])
    with engine.begin() as db:
        actor(db, u["advisor"])
        assert projection(db) == []


def test_view_catalog_and_restricted_query_paths(profiles):
    engine, u = profiles
    with engine.begin() as db:
        assert execute(db, """
            SELECT pg_get_userbyid(c.relowner), c.reloptions
            FROM pg_class c WHERE c.oid = CAST(:view AS regclass)
        """, view=VIEW).one() == ("rh_mask", ["security_invoker=false", "security_barrier=true"])
        assert execute(db, """
            SELECT attname, format_type(atttypid, atttypmod) FROM pg_attribute
            WHERE attrelid=CAST(:view AS regclass) AND attnum>0 AND NOT attisdropped ORDER BY attnum
        """, view=VIEW).all() == [
            ("user_id", "bigint"), ("display_name", "text"), ("masked_email", "text"), ("masked_phone", "text")
        ]
        assert db.exec_driver_sql("SELECT rolcanlogin, rolsuper, rolbypassrls FROM pg_roles WHERE rolname='rh_mask'").one() == (
            False, False, False
        )
        db.exec_driver_sql("SET LOCAL SESSION AUTHORIZATION rh_app")
        actor(db, u["leader"])
        for statement in (
            "SET ROLE rh_mask", "SELECT email FROM public.users", "SELECT phone FROM public.users",
            "SELECT password_hash FROM public.users", f"SELECT email FROM {VIEW}",
            f"SELECT p.user_id FROM {VIEW} p JOIN public.users u ON u.email = p.masked_email",
            f"SELECT p.user_id FROM {VIEW} p WHERE EXISTS (SELECT 1 FROM public.users u WHERE u.phone = p.masked_phone)",
            "SELECT rh_private.can_mask_student(1)",
        ):
            deny(db, statement, "42703" if statement == f"SELECT email FROM {VIEW}" else "42501")
        db.exec_driver_sql("CREATE TEMP TABLE users (id bigint, email text) ON COMMIT DROP")
        db.exec_driver_sql("SET LOCAL search_path = pg_temp, public")
        assert projection(db) == sorted((u["leader"], u["peer"]))
        assert db.exec_driver_sql(f"SELECT DISTINCT masked_email, masked_phone FROM {VIEW}").all() == [
            ("r***", "****42")
        ]
        # Harmless temporary predicate probes only synthetic integer IDs.
        db.exec_driver_sql(f"""
            CREATE FUNCTION pg_temp.fixture_visible_only(subject bigint) RETURNS boolean
            LANGUAGE plpgsql AS $fixture$
            BEGIN
                IF subject NOT IN ({u['leader']}, {u['peer']}) THEN
                    RAISE EXCEPTION 'Unexpected synthetic row reached the caller predicate';
                END IF;
                RETURN true;
            END
            $fixture$
        """)
        assert db.exec_driver_sql(f"""
            SELECT user_id FROM {VIEW} WHERE pg_temp.fixture_visible_only(user_id) ORDER BY user_id
        """).scalars().all() == sorted((u["leader"], u["peer"]))
    with engine.begin() as db:
        db.exec_driver_sql("SET LOCAL SESSION AUTHORIZATION rh_observer")
        actor(db, u["leader"], role="rh_observer")
        deny(db, f"SELECT user_id FROM {VIEW}")
        deny(db, "SET ROLE rh_mask")


def test_masking_downgrade_restores_previous_view_privileges(privacy_database):
    engine, _ = privacy_database
    with engine.connect() as db:
        migrate(db, RH009_HEAD)
        baseline = db.exec_driver_sql(f"""
            SELECT relacl, reloptions, relowner, pg_get_viewdef(oid) FROM pg_class WHERE oid='{VIEW}'::regclass
        """).one()
        db.rollback()
        migrate(db, "0019_production_masking")
        migrate(db, RH009_HEAD, downgrade=True)
        assert db.exec_driver_sql(f"""
            SELECT relacl, reloptions, relowner, pg_get_viewdef(oid) FROM pg_class WHERE oid='{VIEW}'::regclass
        """).one() == baseline
        assert db.exec_driver_sql("SELECT to_regprocedure('public.fn_mask_phone(text)')").scalar_one() is None
        db.rollback()
        migrate(db, "0019_production_masking")
        assert db.exec_driver_sql(f"SELECT relowner::regrole::text FROM pg_class WHERE oid='{VIEW}'::regclass").scalar_one() == "rh_mask"
