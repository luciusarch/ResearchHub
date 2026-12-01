\set ON_ERROR_STOP on
\pset pager off
\pset format unaligned
\pset fieldsep ' | '

SELECT current_setting('server_version') AS postgres, version_num AS alembic
FROM public.alembic_version;

SELECT p.proname AS routine,
       p.prokind AS kind,
       l.lanname AS language,
       pg_get_function_arguments(p.oid) AS arguments,
       pg_get_function_identity_arguments(p.oid) AS identity_arguments,
       p.proargmodes AS modes,
       p.prosecdef AS security_definer,
       p.proconfig AS settings,
       pg_get_userbyid(p.proowner) AS owner,
       p.proacl AS acl,
       EXISTS (
           SELECT 1 FROM aclexplode(COALESCE(p.proacl, acldefault('f', p.proowner))) a
           WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE'
       ) AS public_execute
FROM pg_catalog.pg_proc p
JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
JOIN pg_catalog.pg_language l ON l.oid = p.prolang
WHERE n.nspname = 'public' AND p.proname ~ '^(sp_|rh006_)'
ORDER BY p.prokind DESC, p.proname, identity_arguments;

SELECT p.proname AS routine, pg_get_functiondef(p.oid) AS definition
FROM pg_catalog.pg_proc p
JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'public' AND p.proname ~ '^(sp_|rh006_)'
ORDER BY p.prokind DESC, p.proname, pg_get_function_identity_arguments(p.oid);
