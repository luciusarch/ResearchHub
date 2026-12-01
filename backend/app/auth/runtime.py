"""Dedicated login engines and fail-closed PostgreSQL account validation."""

from sqlalchemy import Connection, Engine, text

BUSINESS_ROLE = "rh_app"
CREDENTIAL_ROLE = "rh_credential_reader"
CREDENTIAL_OWNER = "rh_credential_owner"


class RuntimeIdentityError(RuntimeError):
    pass


def check_identity(db: Connection, expected: str, *, check_acl: bool = True) -> None:
    actual = db.execute(text("""
        SELECT session_user::text AS session_name, current_user::text AS role_name,
               r.rolcanlogin AND NOT (r.rolsuper OR r.rolbypassrls OR r.rolcreatedb
                   OR r.rolcreaterole OR r.rolreplication OR r.rolinherit)
                   AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members WHERE member = r.oid) AS restricted,
               pg_catalog.current_setting('row_security') = 'on' AS rls
        FROM pg_catalog.pg_roles AS r WHERE r.rolname = current_user
    """)).one()
    if tuple(actual) != (expected, expected, True, True):
        raise RuntimeIdentityError("Unexpected PostgreSQL runtime identity.")
    if not check_acl:
        return
    capabilities = db.execute(text("""
        SELECT pg_catalog.has_schema_privilege(n.oid, 'CREATE') AS can_create,
               pg_catalog.has_schema_privilege(n.oid, 'USAGE') AS schema_usage,
               pg_catalog.has_function_privilege(p.oid, 'EXECUTE') AS credential_lookup,
               p.prosecdef AND p.proowner = CAST(:owner AS pg_catalog.regrole)
                   AND p.proconfig @> ARRAY['search_path=pg_catalog, pg_temp', 'row_security=on']
                   AND u.relrowsecurity AND u.relforcerowsecurity AS credential_boundary,
               pg_catalog.has_column_privilege(u.oid, 'email', 'SELECT') AS raw_email,
               pg_catalog.has_column_privilege(u.oid, 'password_hash', 'SELECT') AS password_hash,
               pg_catalog.has_table_privilege(t.oid, 'INSERT,UPDATE,DELETE,TRUNCATE') AS direct_write,
               pg_catalog.has_schema_privilege(pub.oid, 'CREATE') AS public_create,
               EXISTS (SELECT FROM pg_catalog.pg_class AS c
                       WHERE c.relowner = current_user::pg_catalog.regrole
                         AND c.relnamespace IN (pub.oid, n.oid)) OR
               EXISTS (SELECT FROM pg_catalog.pg_database AS d
                       WHERE d.datname = pg_catalog.current_database()
                         AND d.datdba = current_user::pg_catalog.regrole) AS owns_data
        FROM pg_catalog.pg_proc AS p
        JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
        JOIN pg_catalog.pg_namespace AS pub ON pub.nspname = 'public'
        JOIN pg_catalog.pg_class AS u ON u.relnamespace = pub.oid AND u.relname = 'users'
        JOIN pg_catalog.pg_class AS t ON t.relnamespace = pub.oid AND t.relname = 'tasks'
        WHERE n.nspname = 'rh_login' AND p.proname = 'lookup_credential'
          AND p.pronargs = 1 AND p.proargtypes[0] = 'pg_catalog.text'::pg_catalog.regtype
    """), {"owner": CREDENTIAL_OWNER}).one_or_none()
    reader = expected == CREDENTIAL_ROLE
    if capabilities is None or tuple(capabilities) != (False, reader, reader, True, False, False, False, False, False):
        raise RuntimeIdentityError("Unexpected PostgreSQL runtime privileges.")


def initialize(engine: Engine, role: str) -> None:
    with engine.connect() as db:
        check_identity(db, role)
