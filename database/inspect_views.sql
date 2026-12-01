\set ON_ERROR_STOP on
\pset pager off
\pset format unaligned
\pset fieldsep ' | '

SET search_path = pg_catalog;

SELECT current_setting('server_version') AS postgres, version_num AS alembic
FROM public.alembic_version;

SELECT c.relname AS view, c.relkind AS kind, c.reloptions AS options,
       pg_get_userbyid(c.relowner) AS owner, c.relacl AS acl,
       EXISTS (
           SELECT 1 FROM aclexplode(COALESCE(c.relacl, acldefault('r', c.relowner))) AS a
           WHERE a.grantee = 0
       ) AS public_has_privileges
FROM pg_catalog.pg_class AS c
JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relname ~ '^v_'
ORDER BY c.relname;

SELECT c.relname AS view, a.attnum AS ordinal, a.attname AS column,
       format_type(a.atttypid, a.atttypmod) AS type
FROM pg_catalog.pg_class AS c
JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
JOIN pg_catalog.pg_attribute AS a ON a.attrelid = c.oid
WHERE n.nspname = 'public' AND c.relkind = 'v' AND c.relname ~ '^v_'
  AND a.attnum > 0 AND NOT a.attisdropped
ORDER BY c.relname, a.attnum;

SELECT v.relname AS view, s.nspname AS referenced_schema, b.relname AS referenced_relation,
       array_agg(a.attname ORDER BY a.attnum) FILTER (WHERE a.attname IS NOT NULL) AS referenced_columns
FROM pg_catalog.pg_class AS v
JOIN pg_catalog.pg_namespace AS n ON n.oid = v.relnamespace
JOIN pg_catalog.pg_rewrite AS r ON r.ev_class = v.oid AND r.rulename = '_RETURN'
JOIN pg_catalog.pg_depend AS d ON d.objid = r.oid AND d.classid = 'pg_catalog.pg_rewrite'::regclass
  AND d.refclassid = 'pg_catalog.pg_class'::regclass AND d.refobjid <> v.oid
JOIN pg_catalog.pg_class AS b ON b.oid = d.refobjid
JOIN pg_catalog.pg_namespace AS s ON s.oid = b.relnamespace
LEFT JOIN pg_catalog.pg_attribute AS a ON a.attrelid = b.oid AND a.attnum = d.refobjsubid
WHERE n.nspname = 'public' AND v.relkind = 'v' AND v.relname ~ '^v_'
GROUP BY v.relname, s.nspname, b.relname
ORDER BY v.relname, s.nspname, b.relname;

SELECT c.relname AS view, pg_get_viewdef(c.oid, true) AS definition
FROM pg_catalog.pg_class AS c
JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'v' AND c.relname ~ '^v_'
ORDER BY c.relname;
