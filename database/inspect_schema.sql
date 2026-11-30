\set ON_ERROR_STOP on
\pset pager off
\pset format unaligned
BEGIN;

CREATE OR REPLACE TEMP VIEW rh_schema_tables AS
SELECT c.oid, c.relname
FROM pg_catalog.pg_class AS c
JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname <> 'alembic_version';

SELECT version();
SELECT version_num FROM public.alembic_version ORDER BY version_num;

SELECT count(*) AS domain_tables FROM rh_schema_tables;
SELECT count(*) AS columns,
       count(*) FILTER (WHERE c.is_nullable = 'NO') AS not_null_columns,
       count(*) FILTER (WHERE c.is_identity = 'YES') AS identity_columns
FROM information_schema.columns AS c
JOIN rh_schema_tables AS t ON t.relname = c.table_name
WHERE c.table_schema = 'public';

SELECT count(*) FILTER (WHERE c.contype = 'p') AS primary_keys,
       count(*) FILTER (WHERE c.contype = 'f') AS foreign_keys,
       count(*) FILTER (WHERE c.contype = 'u') AS unique_constraints,
       count(*) FILTER (WHERE c.contype = 'c') AS checks,
       count(*) FILTER (WHERE c.contype IN ('p', 'f', 'u') AND cardinality(c.conkey) > 1)
           AS composite_keys
FROM pg_catalog.pg_constraint AS c
JOIN rh_schema_tables AS t ON t.oid = c.conrelid;

SELECT t.relname AS domain_table FROM rh_schema_tables AS t ORDER BY t.relname;

SELECT t.relname AS domain_table, c.column_name,
       pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
       c.is_nullable, c.column_default, c.identity_generation
FROM information_schema.columns AS c
JOIN rh_schema_tables AS t ON t.relname = c.table_name
JOIN pg_catalog.pg_attribute AS a ON a.attrelid = t.oid AND a.attname = c.column_name
WHERE c.table_schema = 'public'
ORDER BY t.relname, c.ordinal_position;

SELECT t.relname AS domain_table, c.conname,
       pg_catalog.pg_get_constraintdef(c.oid) AS definition
FROM pg_catalog.pg_constraint AS c
JOIN rh_schema_tables AS t ON t.oid = c.conrelid
WHERE c.contype IN ('p', 'f', 'u', 'c')
ORDER BY t.relname, c.contype, c.conname;

SELECT t.relname AS domain_table, i.relname AS index_name,
       CASE
           WHEN c.oid IS NOT NULL THEN 'supports PK/UNIQUE constraint'
           WHEN x.indisunique AND x.indpred IS NOT NULL THEN 'enforces partial unique index'
           WHEN x.indisunique AND x.indexprs IS NOT NULL THEN 'enforces unique expression index'
           WHEN x.indisunique THEN 'enforces unique index'
           ELSE 'other index'
       END AS purpose,
       pg_catalog.pg_get_indexdef(x.indexrelid) AS definition
FROM pg_catalog.pg_index AS x
JOIN rh_schema_tables AS t ON t.oid = x.indrelid
JOIN pg_catalog.pg_class AS i ON i.oid = x.indexrelid
LEFT JOIN pg_catalog.pg_constraint AS c
    ON c.conindid = x.indexrelid AND c.conrelid = t.oid AND c.contype IN ('p', 'u')
ORDER BY t.relname, i.relname;

SELECT count(*) AS domain_indexes,
       count(*) FILTER (WHERE x.indisunique AND x.indexprs IS NOT NULL)
           AS unique_expression_indexes,
       count(*) FILTER (WHERE x.indisunique AND x.indpred IS NOT NULL)
           AS unique_partial_indexes
FROM pg_catalog.pg_index AS x
JOIN rh_schema_tables AS t ON t.oid = x.indrelid;

SELECT count(*) FILTER (WHERE g.tgconstraint = 0) AS regular_triggers,
       count(*) FILTER (WHERE g.tgconstraint <> 0) AS constraint_triggers,
       count(*) FILTER (WHERE g.tgdeferrable) AS deferrable_triggers,
       count(*) FILTER (WHERE g.tginitdeferred) AS initially_deferred_triggers
FROM pg_catalog.pg_trigger AS g
JOIN rh_schema_tables AS t ON t.oid = g.tgrelid
WHERE NOT g.tgisinternal;

SELECT t.relname AS domain_table, g.tgname AS trigger_name,
       g.tgconstraint <> 0 AS is_constraint_trigger,
       g.tgdeferrable, g.tginitdeferred, g.tgenabled,
       pg_catalog.pg_get_triggerdef(g.oid) AS definition
FROM pg_catalog.pg_trigger AS g
JOIN rh_schema_tables AS t ON t.oid = g.tgrelid
WHERE NOT g.tgisinternal
ORDER BY t.relname, g.tgname;

SELECT count(*) AS integrity_functions,
       count(*) FILTER (WHERE p.prorettype = 'pg_catalog.trigger'::regtype)
           AS trigger_functions
FROM pg_catalog.pg_proc AS p
JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
WHERE n.nspname = 'public' AND starts_with(p.proname, 'rh004_');

SELECT p.oid::regprocedure AS integrity_function,
       p.prorettype = 'pg_catalog.trigger'::regtype AS returns_trigger,
       p.prosecdef AS security_definer, p.provolatile AS volatility,
       pg_catalog.pg_get_functiondef(p.oid) AS definition
FROM pg_catalog.pg_proc AS p
JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
WHERE n.nspname = 'public' AND starts_with(p.proname, 'rh004_')
ORDER BY p.proname, pg_catalog.pg_get_function_identity_arguments(p.oid);

ROLLBACK;
