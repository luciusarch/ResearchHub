"""Check that native administration is available only through its reviewed entry points."""

from sqlalchemy import text


def administration_boundary_is_safe(db, business: bool) -> bool:
    result = db.execute(text("""
        WITH expected(name, args, kind, owner) AS (VALUES
            ('fn_admin_accounts', '', 'f', 'rh_command'),
            ('sp_admin_set_role', 'bigint, text, boolean', 'p', 'rh_command'),
            ('sp_admin_set_account_status', 'bigint, boolean, boolean', 'p', 'rh_command'),
            ('sp_change_own_password', 'text, text', 'p', 'rh_credential_owner')
        ), installed AS (
            SELECT p.*, e.args, e.kind, e.owner
            FROM pg_catalog.pg_proc p JOIN expected e ON e.name=p.proname
            WHERE p.pronamespace='public'::regnamespace
        )
        SELECT CASE WHEN count(*)=0 THEN NOT EXISTS (
              SELECT FROM pg_catalog.pg_trigger
              WHERE tgrelid=(SELECT oid FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace AND relname='audit_logs') AND tgname='rh023_validate_audit'
            )
            ELSE count(*)=4
              AND count(DISTINCT proname)=4
              AND bool_and(
                pg_catalog.oidvectortypes(proargtypes)=args AND prokind::text=kind AND prosecdef
                AND proowner=owner::regrole
                AND proconfig @> ARRAY['search_path=pg_catalog, pg_temp','row_security=on']
                AND pg_catalog.has_function_privilege(oid,'EXECUTE')=:business
                AND NOT EXISTS (
                  SELECT FROM pg_catalog.aclexplode(coalesce(proacl,pg_catalog.acldefault('f',proowner))) g
                  WHERE g.privilege_type='EXECUTE' AND (g.grantee NOT IN (proowner,'rh_app'::regrole) OR
                     (g.grantee='rh_app'::regrole AND g.is_grantable)))
                AND EXISTS (SELECT FROM pg_catalog.pg_roles r WHERE r.oid=proowner AND NOT
                   (r.rolcanlogin OR r.rolsuper OR r.rolbypassrls OR r.rolinherit OR r.rolcreatedb OR
                    r.rolcreaterole OR r.rolreplication))
              )
              AND NOT pg_catalog.has_any_column_privilege((SELECT oid FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace AND relname='users'),'INSERT,UPDATE')
              AND NOT pg_catalog.has_any_column_privilege((SELECT oid FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace AND relname='user_roles'),'INSERT,UPDATE')
              AND NOT pg_catalog.has_table_privilege((SELECT oid FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace AND relname='users'),'DELETE,TRUNCATE')
              AND NOT pg_catalog.has_table_privilege((SELECT oid FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace AND relname='user_roles'),'DELETE,TRUNCATE')
            END
        FROM installed
    """), {"business": business}).scalar_one()
    return result is True
