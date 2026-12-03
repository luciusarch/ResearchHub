\set ON_ERROR_STOP on
\pset format unaligned
\pset null '[null]'

SELECT split_part(pg_catalog.version(), ' on ', 1) AS postgresql;
SELECT version_num AS revision FROM public.alembic_version;

WITH domain AS (
    SELECT oid, relrowsecurity, relforcerowsecurity FROM pg_catalog.pg_class
    WHERE relnamespace = 'public'::regnamespace AND relkind = 'r' AND relname <> 'alembic_version'
), history AS (
    SELECT oid, relrowsecurity, relforcerowsecurity FROM pg_catalog.pg_class
    WHERE oid = pg_catalog.to_regclass('rh_private.recommendation_consent_events')
)
SELECT metric, public_domain, private_consent
FROM (
    SELECT 1 AS ord, 'tables' AS metric, (SELECT count(*) FROM domain) AS public_domain,
           (SELECT count(*) FROM history) AS private_consent
    UNION ALL SELECT 2, 'columns',
        (SELECT count(*) FROM pg_catalog.pg_attribute WHERE attrelid IN (SELECT oid FROM domain) AND attnum > 0 AND NOT attisdropped),
        (SELECT count(*) FROM pg_catalog.pg_attribute WHERE attrelid IN (SELECT oid FROM history) AND attnum > 0 AND NOT attisdropped)
    UNION ALL SELECT 3, 'constraints (including NOT NULL)',
        (SELECT count(*) FROM pg_catalog.pg_constraint WHERE conrelid IN (SELECT oid FROM domain)),
        (SELECT count(*) FROM pg_catalog.pg_constraint WHERE conrelid IN (SELECT oid FROM history))
    UNION ALL SELECT 4, 'indexes',
        (SELECT count(*) FROM pg_catalog.pg_index WHERE indrelid IN (SELECT oid FROM domain)),
        (SELECT count(*) FROM pg_catalog.pg_index WHERE indrelid IN (SELECT oid FROM history))
    UNION ALL SELECT 5, 'RLS policies',
        (SELECT count(*) FROM pg_catalog.pg_policy WHERE polrelid IN (SELECT oid FROM domain)),
        (SELECT count(*) FROM pg_catalog.pg_policy WHERE polrelid IN (SELECT oid FROM history))
    UNION ALL SELECT 6, 'ENABLE and FORCE RLS tables',
        (SELECT count(*) FROM domain WHERE relrowsecurity AND relforcerowsecurity),
        (SELECT count(*) FROM history WHERE relrowsecurity AND relforcerowsecurity)
) AS metrics
ORDER BY ord;

SELECT count(*) FILTER (WHERE prokind = 'p') AS public_procedures,
       count(*) FILTER (WHERE prokind = 'f' AND left(proname, 3) = 'fn_') AS canonical_functions
FROM pg_catalog.pg_proc WHERE pronamespace = 'public'::regnamespace;
SELECT count(*) AS public_views FROM pg_catalog.pg_class
WHERE relnamespace = 'public'::regnamespace AND relkind = 'v';

SELECT n.nspname AS schema, p.proname AS routine, pg_catalog.pg_get_function_identity_arguments(p.oid) AS arguments,
       pg_catalog.pg_get_function_result(p.oid) AS result, pg_catalog.pg_get_userbyid(p.proowner) AS owner,
       p.provolatile AS volatility, p.prosecdef AS definer, p.proconfig AS settings,
       pg_catalog.has_function_privilege('rh_app', p.oid, 'EXECUTE') AS app_execute,
       pg_catalog.has_function_privilege('rh_credential_reader', p.oid, 'EXECUTE') AS reader_execute,
       EXISTS (SELECT FROM pg_catalog.aclexplode(coalesce(p.proacl, pg_catalog.acldefault('f', p.proowner))) AS a
               WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE') AS public_execute
FROM pg_catalog.pg_proc AS p JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
WHERE n.nspname = 'rh_team'
   OR (n.nspname = 'rh_private' AND p.proname IN ('require_recommendation_student', 'recommendation_context',
                                               'eligible_recommendation_ids', 'recommendation_project_active'))
   OR (n.nspname = 'public' AND p.proname IN ('fn_calculate_team_compatibility', 'fn_recommend_team_members'))
ORDER BY n.nspname, p.proname;

SELECT r.rolname AS managed_role, r.rolcanlogin AS login,
       r.rolsuper OR r.rolbypassrls OR r.rolinherit OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication AS elevated,
       EXISTS (SELECT FROM pg_catalog.pg_auth_members AS m WHERE r.oid IN (m.member, m.roleid)) AS membership
FROM pg_catalog.pg_roles AS r
WHERE r.rolname IN ('rh_app', 'rh_authz', 'rh_command', 'rh_report', 'rh_mask', 'rh_observer', 'rh_owner',
                   'rh_credential_owner', 'rh_credential_reader')
   OR (r.rolname = 'rh_recommend' AND pg_catalog.to_regnamespace('rh_team') IS NOT NULL)
ORDER BY r.rolname;

SELECT table_schema, table_name, column_name, data_type, is_nullable, is_identity
FROM information_schema.columns
WHERE (table_schema = 'public' AND table_name = 'recommendation_profiles')
   OR (table_schema = 'rh_private' AND table_name = 'recommendation_consent_events')
ORDER BY table_schema, table_name, ordinal_position;

SELECT schemaname, tablename, policyname, roles, cmd, qual, with_check
FROM pg_catalog.pg_policies WHERE policyname LIKE 'rh019_%'
ORDER BY schemaname, tablename, policyname;

SELECT conname, pg_catalog.pg_get_constraintdef(oid) AS definition
FROM pg_catalog.pg_constraint
WHERE conrelid = pg_catalog.to_regclass('rh_private.recommendation_consent_events')
   OR conname = 'ck_recommendation_profiles_consent_state'
ORDER BY conname;

SELECT tgname AS append_only_trigger, pg_catalog.pg_get_triggerdef(oid) AS definition
FROM pg_catalog.pg_trigger
WHERE tgrelid = pg_catalog.to_regclass('rh_private.recommendation_consent_events') AND NOT tgisinternal;
