import pytest
from sqlalchemy.exc import DBAPIError

from .conftest import actor


@pytest.mark.parametrize("setting", [None, "", "01", "-1", "0", "NaN", "9223372036854775808", 9223372036854775807])
def test_invalid_context_exposes_no_rows(authorization_engine, setting):
    with authorization_engine.begin() as connection:
        session, effective = actor(connection, setting)
        assert session != effective == "rh_app"
        assert connection.exec_driver_sql("SELECT id FROM public.users").all() == []
        assert connection.exec_driver_sql("SELECT id FROM public.projects").all() == []
        print(f"context={setting!r} effective={effective} users=0 projects=0")


def test_own_profile_without_private_columns_and_forced_security(authorization_engine):
    with authorization_engine.begin() as connection:
        subject = connection.exec_driver_sql(
            "SELECT min(id) FROM public.users WHERE is_active"
        ).scalar_one()
        assert connection.exec_driver_sql("""
            SELECT count(*), count(*) FILTER (WHERE c.relrowsecurity),
                   count(*) FILTER (WHERE c.relforcerowsecurity)
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname <> 'alembic_version'
        """).one() == (20, 20, 20)
        actor(connection, subject)
        assert connection.exec_driver_sql("SELECT id FROM public.users").scalars().all() == [subject]
        for expression in ("email", "phone", "password_hash", "*"):
            with pytest.raises(DBAPIError) as failure, connection.begin_nested():
                connection.exec_driver_sql(f"SELECT {expression} FROM public.users")
            assert failure.value.orig.sqlstate == "42501"
        with pytest.raises(DBAPIError) as failure, connection.begin_nested():
            connection.exec_driver_sql("SELECT rh_private.actor_id()")
        assert failure.value.orig.sqlstate == "42501"
