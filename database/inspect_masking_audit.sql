\set ON_ERROR_STOP on
\pset pager off
\pset format unaligned
\pset null '[null]'

SELECT current_setting('server_version') AS postgresql, current_user AS inspector;
SELECT version_num AS revision FROM public.alembic_version;

\echo Managed owners and role attributes
SELECT rolname, rolcanlogin, rolinherit, rolsuper, rolbypassrls,
       rolcreatedb, rolcreaterole, rolreplication
FROM pg_catalog.pg_roles
WHERE rolname IN ('rh_owner','rh_app','rh_authz','rh_mask','rh_command','rh_report','rh_observer')
ORDER BY rolname;

\echo Managed memberships
SELECT parent.rolname AS granted_role, child.rolname AS member, m.inherit_option, m.set_option, m.admin_option
FROM pg_catalog.pg_auth_members m
JOIN pg_catalog.pg_roles parent ON parent.oid=m.roleid
JOIN pg_catalog.pg_roles child ON child.oid=m.member
WHERE parent.rolname IN ('rh_mask','rh_command','rh_owner','rh_report','rh_app','rh_observer','rh_authz')
ORDER BY 1,2;

\echo RLS totals and policy targets
SELECT count(*) AS domain_tables, count(*) FILTER (WHERE relrowsecurity) AS rls,
       count(*) FILTER (WHERE relforcerowsecurity) AS forced
FROM pg_catalog.pg_class
WHERE relnamespace='public'::regnamespace AND relkind='r' AND relname<>'alembic_version';
SELECT roles, count(*) FROM pg_catalog.pg_policies WHERE schemaname='public' GROUP BY roles ORDER BY roles;
SELECT tablename, policyname, roles, cmd, qual, with_check
FROM pg_catalog.pg_policies
WHERE schemaname='public' AND tablename IN ('users','audit_logs')
ORDER BY tablename, policyname;

\echo Protected relations and views
SELECT c.relname, pg_catalog.pg_get_userbyid(c.relowner) AS owner, c.reloptions,
       c.relrowsecurity, c.relforcerowsecurity, c.relacl,
       CASE WHEN c.relkind='v' THEN pg_catalog.pg_get_viewdef(c.oid) END AS definition
FROM pg_catalog.pg_class c
WHERE c.oid IN ('public.users'::regclass, 'public.audit_logs'::regclass, 'public.audit_logs_id_seq'::regclass,
                'public.v_masked_student_profiles'::regclass, 'public.v_audit_events'::regclass)
ORDER BY relname;

\echo Exact view columns and relevant explicit source ACLs
SELECT a.attrelid::regclass, a.attname, pg_catalog.format_type(a.atttypid, a.atttypmod), a.attacl
FROM pg_catalog.pg_attribute a
WHERE a.attnum>0 AND NOT a.attisdropped AND (
    a.attrelid IN ('public.v_masked_student_profiles'::regclass, 'public.v_audit_events'::regclass) OR
    (a.attrelid IN ('public.users'::regclass, 'public.audit_logs'::regclass,
                    'public.projects'::regclass, 'public.project_members'::regclass,
                    'public.applications'::regclass, 'public.tasks'::regclass,
                    'public.expenses'::regclass) AND a.attacl IS NOT NULL)
)
ORDER BY a.attrelid::regclass::text, a.attnum;

\echo Canonical mask dependencies
SELECT DISTINCT rewrite.ev_class::regclass AS view_name, dependency.refobjid::regprocedure AS routine
FROM pg_catalog.pg_rewrite rewrite
JOIN pg_catalog.pg_depend dependency ON dependency.objid=rewrite.oid
WHERE rewrite.ev_class='public.v_masked_student_profiles'::regclass
  AND dependency.classid='pg_rewrite'::regclass AND dependency.refclassid='pg_proc'::regclass
ORDER BY routine;

\echo Mask and internal routine properties
SELECT n.nspname, p.proname, pg_catalog.pg_get_function_identity_arguments(p.oid) AS arguments,
       p.proowner::regrole AS owner, p.provolatile, p.proisstrict, p.prosecdef, p.proparallel,
       p.proconfig, p.proacl, EXISTS (
           SELECT FROM pg_catalog.aclexplode(COALESCE(p.proacl, acldefault('f',p.proowner))) a
           WHERE a.grantee=0 AND a.privilege_type='EXECUTE'
       ) AS public_execute
FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
WHERE (n.nspname='public' AND p.proname IN ('fn_mask_email','fn_mask_phone'))
   OR (n.nspname='rh_private' AND p.proname IN (
       'can_mask_student','audit_positive_id','audit_violation','guard_audit_insert','reject_audit_mutation'))
ORDER BY n.nspname, p.proname;

\echo Audit constraints and validation triggers
SELECT conname, pg_catalog.pg_get_constraintdef(oid) AS definition FROM pg_catalog.pg_constraint
WHERE conrelid='public.audit_logs'::regclass ORDER BY conname;
SELECT tgname, pg_catalog.pg_get_triggerdef(oid) AS definition FROM pg_catalog.pg_trigger
WHERE tgrelid='public.audit_logs'::regclass AND NOT tgisinternal ORDER BY tgname;

\echo Managed default ACLs
SELECT defaclrole::regrole AS owner, defaclnamespace, defaclobjtype, defaclacl
FROM pg_catalog.pg_default_acl
WHERE defaclrole::regrole::text IN ('rh_owner','rh_app','rh_authz','rh_mask','rh_command','rh_report','rh_observer')
ORDER BY defaclrole::regrole::text, defaclobjtype;
