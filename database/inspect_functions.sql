\set ON_ERROR_STOP on
\pset pager off
\pset format unaligned
\pset fieldsep ' | '

SET search_path = pg_catalog;

SELECT current_setting('server_version') AS postgres, version_num AS alembic
FROM public.alembic_version;

SELECT p.proname AS function, p.prokind AS kind, l.lanname AS language,
       pg_get_function_identity_arguments(p.oid) AS arguments, pg_get_function_result(p.oid) AS result,
       p.provolatile AS volatility, p.proisstrict AS strict, p.prosecdef AS security_definer,
       p.proparallel AS parallel, p.proconfig AS settings,
       pg_get_userbyid(p.proowner) AS owner, p.proacl AS acl,
       EXISTS (
           SELECT 1 FROM aclexplode(COALESCE(p.proacl, acldefault('f', p.proowner))) AS a
           WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE'
       ) AS public_execute
FROM pg_catalog.pg_proc AS p
JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
JOIN pg_catalog.pg_language AS l ON l.oid = p.prolang
WHERE n.nspname = 'public' AND p.proname ~ '^fn_'
ORDER BY p.proname, pg_get_function_identity_arguments(p.oid);

SELECT DISTINCT p.proname AS function, s.nspname AS view_schema, v.relname AS referenced_view
FROM pg_catalog.pg_proc AS p
JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
JOIN pg_catalog.pg_depend AS d ON d.objid = p.oid AND d.classid = 'pg_catalog.pg_proc'::regclass
  AND d.refclassid = 'pg_catalog.pg_class'::regclass
JOIN pg_catalog.pg_class AS v ON v.oid = d.refobjid AND v.relkind = 'v'
JOIN pg_catalog.pg_namespace AS s ON s.oid = v.relnamespace
WHERE n.nspname = 'public' AND p.proname ~ '^fn_'
ORDER BY 1, 2, 3;

SELECT DISTINCT v.relname AS view, p.proname AS referenced_function,
       pg_get_function_identity_arguments(p.oid) AS arguments
FROM pg_catalog.pg_class AS v
JOIN pg_catalog.pg_namespace AS n ON n.oid = v.relnamespace
JOIN pg_catalog.pg_rewrite AS r ON r.ev_class = v.oid AND r.rulename = '_RETURN'
JOIN pg_catalog.pg_depend AS d ON d.objid = r.oid AND d.classid = 'pg_catalog.pg_rewrite'::regclass
  AND d.refclassid = 'pg_catalog.pg_proc'::regclass
JOIN pg_catalog.pg_proc AS p ON p.oid = d.refobjid
JOIN pg_catalog.pg_namespace AS s ON s.oid = p.pronamespace
WHERE n.nspname = 'public' AND v.relkind = 'v' AND s.nspname = 'public' AND p.proname ~ '^fn_'
ORDER BY 1, 2, 3;

SELECT v.relname AS view, v.reloptions AS options, v.relacl AS acl,
       EXISTS (
           SELECT 1 FROM aclexplode(COALESCE(v.relacl, acldefault('r', v.relowner))) AS a
           WHERE a.grantee = 0
       ) AS public_has_privileges,
       pg_get_viewdef(v.oid, true) AS definition
FROM pg_catalog.pg_class AS v
WHERE v.oid = 'public.v_masked_student_profiles'::regclass;

SELECT p.proname AS function, pg_get_functiondef(p.oid) AS definition
FROM pg_catalog.pg_proc AS p
JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
WHERE n.nspname = 'public' AND p.proname ~ '^fn_'
ORDER BY p.proname, pg_get_function_identity_arguments(p.oid);
