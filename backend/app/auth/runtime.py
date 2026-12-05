"""Dedicated login engines and fail-closed PostgreSQL account validation."""

from sqlalchemy import Connection, Engine, text

from app.auth.administration_runtime import administration_boundary_is_safe
from app.auth.library_runtime import library_boundary_is_safe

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
    check_recommendation_boundary(db, expected)
    if not library_boundary_is_safe(db):
        raise RuntimeIdentityError("Unexpected PostgreSQL Library and Mentor privileges.")
    if not administration_boundary_is_safe(db, not reader):
        raise RuntimeIdentityError("Unexpected PostgreSQL Administration privileges.")


def check_recommendation_boundary(db: Connection, expected: str) -> None:
    if not db.scalar(text("""
        SELECT pg_catalog.to_regnamespace('rh_team') IS NOT NULL OR EXISTS (
            SELECT FROM pg_catalog.pg_attribute AS a
            JOIN pg_catalog.pg_class AS c ON c.oid = a.attrelid
            JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = 'recommendation_profiles'
              AND a.attname = 'consent_version' AND NOT a.attisdropped
        )
    """)):
        return
    safe = db.scalar(text("""
        SELECT NOT (r.rolcanlogin OR r.rolsuper OR r.rolbypassrls OR r.rolinherit
                    OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication)
           AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members AS m
                           WHERE m.member = r.oid OR m.roleid = r.oid)
           AND NOT pg_catalog.has_database_privilege(r.oid, pg_catalog.current_database(), 'CREATE')
           AND pg_catalog.has_schema_privilege(n.oid, 'USAGE') = :app
           AND NOT pg_catalog.has_schema_privilege(n.oid, 'CREATE')
           AND NOT pg_catalog.has_schema_privilege(private.oid, 'USAGE')
           AND NOT pg_catalog.has_any_column_privilege(c.oid, 'SELECT,INSERT,UPDATE,REFERENCES')
           AND NOT pg_catalog.has_table_privilege(c.oid, 'DELETE,TRUNCATE,TRIGGER')
           AND NOT pg_catalog.has_any_column_privilege(h.oid, 'SELECT,INSERT,UPDATE,REFERENCES')
           AND NOT pg_catalog.has_table_privilege(h.oid, 'DELETE,TRUNCATE,TRIGGER')
           AND c.relrowsecurity AND c.relforcerowsecurity AND h.relrowsecurity AND h.relforcerowsecurity
        FROM pg_catalog.pg_roles AS r
        JOIN pg_catalog.pg_namespace AS n ON n.nspname = 'rh_team'
        JOIN pg_catalog.pg_namespace AS private ON private.nspname = 'rh_private'
        JOIN pg_catalog.pg_class AS h ON h.relnamespace = private.oid AND h.relname = 'recommendation_consent_events'
        JOIN pg_catalog.pg_namespace AS published ON published.nspname = 'public'
        JOIN pg_catalog.pg_class AS c ON c.relnamespace = published.oid AND c.relname = 'recommendation_profiles'
        WHERE r.rolname = 'rh_recommend'
    """), {"app": expected == BUSINESS_ROLE})
    routines = db.execute(text("""
        SELECT n.nspname, p.proname, pg_catalog.oidvectortypes(p.proargtypes) AS arguments,
               p.prosecdef = (n.nspname = 'rh_team')
                 AND p.proowner = (CASE WHEN n.nspname = 'rh_team' THEN 'rh_recommend'
                                        ELSE 'rh_owner' END)::pg_catalog.regrole
                 AND p.provolatile = CASE WHEN p.proname IN (
                     'grant_recommendation_consent', 'update_recommendation_preferences',
                     'withdraw_recommendation_consent') THEN 'v'::"char" ELSE 's'::"char" END
                 AND p.proconfig @> ARRAY['search_path=pg_catalog, pg_temp', 'row_security=on']
                 AND NOT EXISTS (
                       SELECT FROM pg_catalog.aclexplode(coalesce(p.proacl, pg_catalog.acldefault('f', p.proowner))) AS g
                       WHERE g.grantee = 0 AND g.privilege_type = 'EXECUTE'
                 ) AS protected,
               pg_catalog.has_function_privilege(p.oid, 'EXECUTE') AS executable
        FROM pg_catalog.pg_proc AS p
        JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
        WHERE n.nspname = 'rh_team'
           OR (n.nspname = 'public' AND p.proname IN ('fn_calculate_team_compatibility', 'fn_recommend_team_members'))
    """)).all()
    contracts = {
        ("rh_team", "grant_recommendation_consent", "integer"),
        ("rh_team", "update_recommendation_preferences", "numeric, text, integer"),
        ("rh_team", "withdraw_recommendation_consent", ""),
        ("rh_team", "calculate_recommendation_compatibility", "bigint, bigint"),
        ("rh_team", "rank_recommendation_candidates", "bigint, integer"),
        ("public", "fn_calculate_team_compatibility", "bigint, bigint"),
        ("public", "fn_recommend_team_members", "bigint, integer"),
    }
    product_reads = {
        ("rh_team", "get_recommendation_profile", ""),
        ("rh_team", "can_discover_recommendations", "bigint"),
        ("rh_team", "recommendation_candidate_name", "bigint, bigint"),
    }
    context_read = {("rh_team", "recommendation_project_context", "bigint")}
    accepted = (contracts, contracts | product_reads, contracts | product_reads | context_read)
    installed = {(row.nspname, row.proname, row.arguments) for row in routines}
    if (safe is not True or len(routines) != len(installed)
            or installed not in accepted
            or any(not row.protected or row.executable != (expected == BUSINESS_ROLE) for row in routines)):
        raise RuntimeIdentityError("Unexpected PostgreSQL recommendation privileges.")


def initialize(engine: Engine, role: str) -> None:
    with engine.connect() as db:
        check_identity(db, role)
