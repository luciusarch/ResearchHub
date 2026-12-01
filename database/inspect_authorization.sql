\set ON_ERROR_STOP on
\pset pager off
\pset format unaligned
\pset null '[null]'

SELECT current_setting('server_version') AS postgresql, current_user AS inspector;
SELECT version_num AS revision FROM public.alembic_version;

\echo Role attributes
SELECT rolname, rolcanlogin, rolinherit, rolsuper, rolcreatedb, rolcreaterole,
       rolreplication, rolbypassrls
FROM pg_catalog.pg_roles
WHERE rolname IN ('rh_owner', 'rh_app', 'rh_authz', 'rh_command', 'rh_report', 'rh_mask', 'rh_observer')
ORDER BY rolname;

\echo Memberships
SELECT r.rolname AS granted_role, member.rolname AS member, m.inherit_option, m.set_option, m.admin_option
FROM pg_catalog.pg_auth_members AS m
JOIN pg_catalog.pg_roles AS r ON r.oid = m.roleid
JOIN pg_catalog.pg_roles AS member ON member.oid = m.member
WHERE r.rolname ~ '^rh_(owner|app|authz|command|report|mask|observer)$'
   OR member.rolname ~ '^rh_(owner|app|authz|command|report|mask|observer)$'
ORDER BY 1, 2;

\echo Schema ownership and access
SELECT nspname, pg_catalog.pg_get_userbyid(nspowner) AS owner, nspacl
FROM pg_catalog.pg_namespace
WHERE nspname IN ('public', 'rh_private', 'rh_observation') ORDER BY nspname;

\echo Table and policy counts
SELECT count(*) AS domain_tables, count(*) FILTER (WHERE c.relrowsecurity) AS rls,
       count(*) FILTER (WHERE c.relforcerowsecurity) AS forced,
       (SELECT count(*) FROM pg_catalog.pg_policies WHERE schemaname = 'public') AS policies
FROM pg_catalog.pg_class AS c JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname <> 'alembic_version';

\echo Relations, views and sequence privileges
SELECT n.nspname, c.relname, c.relkind, pg_catalog.pg_get_userbyid(c.relowner) AS owner,
       c.relrowsecurity, c.relforcerowsecurity, c.reloptions, c.relacl
FROM pg_catalog.pg_class AS c JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname IN ('public', 'rh_observation') AND c.relkind IN ('r', 'S', 'v')
ORDER BY n.nspname, c.relkind, c.relname;

\echo Column ACLs
SELECT c.relname, a.attname, a.attacl
FROM pg_catalog.pg_attribute AS a
JOIN pg_catalog.pg_class AS c ON c.oid = a.attrelid
JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND a.attnum > 0 AND a.attacl IS NOT NULL
ORDER BY c.relname, a.attnum;

\echo Explicit policy targets, actions and predicates
SELECT tablename, policyname, permissive, roles, cmd, qual, with_check
FROM pg_catalog.pg_policies WHERE schemaname = 'public' ORDER BY tablename, policyname;

\echo Routine security and grants
SELECT n.nspname, p.proname, pg_catalog.pg_get_function_identity_arguments(p.oid) AS arguments,
       p.prokind, pg_catalog.pg_get_userbyid(p.proowner) AS owner, p.prosecdef, p.proconfig, p.proacl
FROM pg_catalog.pg_proc AS p JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
WHERE n.nspname IN ('public', 'rh_private')
ORDER BY n.nspname, p.proname, arguments;

\echo Default ACLs for managed roles
SELECT r.rolname AS owner, n.nspname, d.defaclobjtype, d.defaclacl
FROM pg_catalog.pg_default_acl AS d
JOIN pg_catalog.pg_roles AS r ON r.oid = d.defaclrole
LEFT JOIN pg_catalog.pg_namespace AS n ON n.oid = d.defaclnamespace
WHERE r.rolname ~ '^rh_(owner|app|authz|command|report|mask|observer)$'
ORDER BY r.rolname, n.nspname, d.defaclobjtype;
