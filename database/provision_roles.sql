-- Run with psql as the cluster administrator before the RH-009 Alembic upgrade.
-- LOGIN and credential configuration for the service roles is external.
\set ON_ERROR_STOP on
BEGIN;
SELECT pg_catalog.pg_advisory_xact_lock(714091, 9);
DO $provision$
DECLARE
    role_name text;
    role_record record;
BEGIN
    FOREACH role_name IN ARRAY ARRAY[
        'rh_owner', 'rh_app', 'rh_authz', 'rh_command', 'rh_report', 'rh_mask', 'rh_observer',
        'rh_credential_owner', 'rh_credential_reader', 'rh_recommend'
    ] LOOP
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = role_name) THEN
            EXECUTE pg_catalog.format(
                'CREATE ROLE %I NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT',
                role_name
            );
        END IF;
        SELECT * INTO STRICT role_record FROM pg_catalog.pg_roles WHERE rolname = role_name;
        IF role_record.rolsuper OR role_record.rolcreatedb OR role_record.rolcreaterole
           OR role_record.rolreplication OR role_record.rolbypassrls OR role_record.rolinherit
           OR (role_record.rolcanlogin AND role_name NOT IN ('rh_app', 'rh_observer', 'rh_credential_reader'))
           OR EXISTS (
               SELECT FROM pg_catalog.pg_auth_members
               WHERE member = role_record.oid
                  OR (roleid = role_record.oid AND
                      (admin_option OR role_name NOT IN ('rh_app', 'rh_observer')))
           )
        THEN
            RAISE EXCEPTION 'Unexpected role attributes or membership for %', role_name;
        END IF;
    END LOOP;
END
$provision$;
COMMIT;
