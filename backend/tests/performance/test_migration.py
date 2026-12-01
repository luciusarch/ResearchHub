"""The optional migration may change indexes only."""

import pytest

from app.benchmark.dataset import BASE, migrate, prepare, snapshot
from app.benchmark.measure import check_security, inventory, structure
from app.benchmark.registry import CANDIDATES, parameters
from app.benchmark.targets import target
from app.core.config import Settings
from app.seed.dataset import DEFAULT_REFERENCE_TIME

FINAL = "0021_performance_indexes"
RETAINED = ("page", "member", "kanban", "expense")


def protected_catalog(db):
    sql = (
        """
        SELECT conrelid::regclass::text,conname,pg_get_constraintdef(oid) FROM pg_constraint
        WHERE connamespace='public'::regnamespace ORDER BY 1,2
        """,
        """
        SELECT tablename, policyname, roles::text, cmd, qual, with_check AS check_expression
        FROM pg_policies WHERE schemaname='public' ORDER BY 1,2
        """,
        """
        SELECT n.nspname,p.proname,pg_get_function_identity_arguments(p.oid),p.prosrc,p.proacl::text
        FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
        WHERE n.nspname IN ('public','rh_private') ORDER BY 1,2,3
        """,
        """
        SELECT relname,pg_get_viewdef(oid),reloptions,relacl::text FROM pg_class
        WHERE relnamespace='public'::regnamespace AND relkind='v' ORDER BY 1
        """,
        """
        SELECT relname,relrowsecurity,relforcerowsecurity FROM pg_class
        WHERE relnamespace='public'::regnamespace AND relkind='r' ORDER BY 1
        """,
        """
        SELECT tgrelid::regclass::text,tgname,pg_get_triggerdef(oid) FROM pg_trigger
        WHERE NOT tgisinternal ORDER BY 1,2
        """,
    )
    return tuple(db.exec_driver_sql(query).all() for query in sql)


def test_index_upgrade_rollback_and_reupgrade_preserve_data_and_security():
    settings = Settings()
    reference = DEFAULT_REFERENCE_TIME
    with target(settings) as (engine, meta):
        case = prepare(engine, settings.model_copy(update={"postgres_db":meta["name"]}),
                       "small", "balanced", 42, reference)
        with engine.begin() as db:
            baseline = inventory(db)
            catalog = protected_catalog(db)
            params = parameters(db, reference)
            assert len(baseline) == 29 and len(catalog[1]) == 70 and len(catalog[3]) == 9
        authorized = check_security(engine, params)
        with pytest.raises(ValueError, match="Student benchmark actor can view audit events"):
            check_security(engine, {**params, "fanout_leader": params["admin"]})
        for revision, downgrade in ((FINAL, False), (BASE, True), (FINAL, False)):
            with engine.connect() as db:
                migrate(db, revision, downgrade=downgrade)
            with engine.begin() as db:
                indexes = inventory(db)
                n = {CANDIDATES[k].name for k in RETAINED} if revision == FINAL else set()
                assert set(indexes) == set(baseline) | n
                assert {name: row for name, row in structure(indexes).items() if name in baseline} == structure(baseline)
                assert all(indexes[name][2] and indexes[name][3] and not indexes[name][4] for name in n)
                assert protected_catalog(db) == catalog
                assert snapshot(db) == (case["counts"],case["fingerprint"])
                assert db.exec_driver_sql("SELECT version_num FROM public.alembic_version").scalar_one() == revision
            assert check_security(engine, params) == authorized
