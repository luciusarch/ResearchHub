\set ON_ERROR_STOP on
\pset format unaligned
\pset null '[null]'
SELECT pg_catalog.version();
SELECT version_num FROM public.alembic_version;

SELECT rolname, rolcanlogin, rolsuper, rolbypassrls, rolinherit, rolcreatedb, rolcreaterole, rolreplication
FROM pg_catalog.pg_roles
WHERE rolname IN ('rh_app','rh_authz','rh_command','rh_report','rh_mask','rh_observer','rh_owner',
                  'rh_credential_owner','rh_credential_reader','rh_recommend')
ORDER BY rolname;

SELECT member.rolname AS member, parent.rolname AS granted_role, m.admin_option, m.inherit_option, m.set_option
FROM pg_catalog.pg_auth_members AS m
JOIN pg_catalog.pg_roles AS member ON member.oid=m.member
JOIN pg_catalog.pg_roles AS parent ON parent.oid=m.roleid
WHERE member.rolname IN ('rh_app','rh_credential_owner','rh_credential_reader')
   OR parent.rolname IN ('rh_app','rh_credential_owner','rh_credential_reader')
ORDER BY 1,2;

SELECT p.oid::regprocedure AS routine, pg_catalog.pg_get_userbyid(p.proowner) AS owner,
       p.prosecdef, p.proconfig, p.proacl,
       EXISTS (SELECT FROM pg_catalog.aclexplode(coalesce(p.proacl, pg_catalog.acldefault('f', p.proowner))) g
               WHERE g.grantee=0 AND g.privilege_type='EXECUTE') AS public_execute
FROM pg_catalog.pg_proc AS p
WHERE p.pronamespace='rh_login'::regnamespace;
SELECT grantee, table_schema, table_name, column_name, privilege_type, is_grantable
FROM information_schema.column_privileges
WHERE grantee IN ('rh_credential_owner','rh_credential_reader')
ORDER BY 1,4;
SELECT policyname, roles, cmd, qual FROM pg_catalog.pg_policies
WHERE schemaname='public' AND policyname='rh_credential_active';
SELECT count(*) AS force_rls_tables FROM pg_catalog.pg_class
WHERE relnamespace='public'::regnamespace AND relkind='r' AND relrowsecurity AND relforcerowsecurity;
SELECT count(*) AS policies FROM pg_catalog.pg_policies WHERE schemaname='public';
SELECT count(*) AS indexes FROM pg_catalog.pg_indexes WHERE schemaname='public' AND tablename<>'alembic_version';
SELECT count(*) AS business_procedures FROM pg_catalog.pg_proc
WHERE pronamespace='public'::regnamespace AND prokind='p';
SELECT count(*) AS reporting_views FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace AND relkind='v';
SELECT count(*) AS canonical_business_functions FROM pg_catalog.pg_proc
WHERE pronamespace='public'::regnamespace AND prokind='f' AND left(proname,3)='fn_';

SELECT count(*) AS managed_roles FROM pg_catalog.pg_roles
WHERE rolname IN ('rh_app','rh_authz','rh_command','rh_report','rh_mask','rh_observer','rh_owner',
                  'rh_credential_owner','rh_credential_reader','rh_recommend');
SELECT count(*) AS protected_consent_tables FROM pg_catalog.pg_class
WHERE relnamespace = pg_catalog.to_regnamespace('rh_private')
  AND relname = 'recommendation_consent_events' AND relkind = 'r'
  AND relrowsecurity AND relforcerowsecurity;
