\set ON_ERROR_STOP on
\pset format unaligned
\pset null '[null]'
SELECT version_num FROM public.alembic_version;
SELECT ix.relname AS index, t.relname AS relation, am.amname AS method,
       pg_get_indexdef(ix.oid) AS definition, pg_get_expr(i.indpred, t.oid) AS predicate,
       pg_get_expr(i.indexprs, t.oid) AS expression, i.indisunique, i.indisprimary,
       con.conname, i.indisvalid, i.indisready, pg_relation_size(ix.oid) AS index_bytes,
       s.idx_scan
FROM pg_catalog.pg_index i
JOIN pg_catalog.pg_class ix ON ix.oid=i.indexrelid
JOIN pg_catalog.pg_class t ON t.oid=i.indrelid
JOIN pg_catalog.pg_am am ON am.oid=ix.relam
LEFT JOIN pg_catalog.pg_constraint con ON con.conindid=ix.oid AND con.conrelid=t.oid
LEFT JOIN pg_catalog.pg_stat_user_indexes s ON s.indexrelid=ix.oid
WHERE t.relnamespace='public'::regnamespace AND t.relname<>'alembic_version'
ORDER BY t.relname, ix.relname;
