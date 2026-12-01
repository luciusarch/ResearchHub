"""Restrict credential access to one active account and a dedicated service."""

from alembic import op

revision = "0022_authentication_access"
down_revision = "0021_performance_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $check$
        BEGIN
            IF (SELECT count(*) FROM pg_catalog.pg_roles AS r
                WHERE r.rolname IN ('rh_credential_owner', 'rh_credential_reader')
                  AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication
                           OR r.rolbypassrls OR r.rolinherit)
                  AND (r.rolname = 'rh_credential_reader' OR NOT r.rolcanlogin)
                  AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members AS m
                                  WHERE m.member = r.oid OR m.roleid = r.oid)) <> 2 THEN
                RAISE EXCEPTION 'Provision and validate credential roles with database/provision_roles.sql';
            END IF;
        END
        $check$
    """)
    op.execute("CREATE SCHEMA rh_login")
    op.execute("REVOKE ALL ON SCHEMA rh_login FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA public, rh_login TO rh_credential_owner")
    op.execute("GRANT USAGE ON SCHEMA rh_login TO rh_credential_reader")
    op.execute("GRANT SELECT (id, email, password_hash, is_active) ON public.users TO rh_credential_owner")
    op.execute("""
        CREATE POLICY rh_credential_active ON public.users
        FOR SELECT TO rh_credential_owner USING (is_active)
    """)
    op.execute("""
        CREATE FUNCTION rh_login.lookup_credential(p_email text)
        RETURNS TABLE (user_id bigint, password_hash text)
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path TO pg_catalog, pg_temp
        SET row_security TO on
        AS $lookup$
            SELECT u.id, u.password_hash
            FROM public.users AS u
            WHERE pg_catalog.octet_length(p_email) BETWEEN 1 AND 320
              AND pg_catalog.btrim(p_email) <> ''
              AND u.is_active
              AND pg_catalog.lower(pg_catalog.btrim(u.email)) =
                  pg_catalog.lower(pg_catalog.btrim(p_email))
        $lookup$
    """)
    op.execute("REVOKE ALL ON FUNCTION rh_login.lookup_credential(text) FROM PUBLIC")
    op.execute("ALTER FUNCTION rh_login.lookup_credential(text) OWNER TO rh_credential_owner")
    op.execute("GRANT EXECUTE ON FUNCTION rh_login.lookup_credential(text) TO rh_credential_reader")


def downgrade() -> None:
    op.execute("DROP FUNCTION rh_login.lookup_credential(text)")
    op.execute("DROP POLICY rh_credential_active ON public.users")
    op.execute("REVOKE SELECT (id, email, password_hash, is_active) ON public.users FROM rh_credential_owner")
    op.execute("REVOKE USAGE ON SCHEMA public FROM rh_credential_owner")
    op.execute("DROP SCHEMA rh_login")
