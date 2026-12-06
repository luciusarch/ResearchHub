"""Extract exact column, key and nullability metadata from a live PostgreSQL catalog.

Runs inside the backend container against an isolated migrated database. It reads only
pg_catalog metadata (no application rows) and writes schema-columns.json.
"""

import json
import os
from pathlib import Path

from sqlalchemy import create_engine, text

engine = create_engine(os.environ["DATABASE_URL"])
out_path = Path(os.environ["RH027_OUT_DIR"]) / "schema-columns.json"

with engine.connect() as conn:
    version = conn.execute(text("SHOW server_version")).scalar_one()
    revision = conn.execute(text("SELECT version_num FROM public.alembic_version")).scalar_one()
    columns = conn.execute(text("""
        SELECT n.nspname AS schema_name, c.relname AS table_name, a.attname AS column_name,
               pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
               NOT a.attnotnull AS nullable, a.attnum AS ordinal
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('public', 'rh_private') AND c.relkind = 'r'
          AND c.relname <> 'alembic_version' AND a.attnum > 0 AND NOT a.attisdropped
        ORDER BY n.nspname, c.relname, a.attnum
    """)).mappings().all()
    constraints = conn.execute(text("""
        SELECT n.nspname AS schema_name, t.relname AS table_name, con.conname, con.contype,
               ARRAY(SELECT a.attname FROM unnest(con.conkey) WITH ORDINALITY k(attnum, ord)
                     JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = k.attnum
                     ORDER BY k.ord) AS columns,
               rn.nspname AS ref_schema, rt.relname AS ref_table,
               CASE WHEN con.contype = 'f' THEN
                 ARRAY(SELECT a.attname FROM unnest(con.confkey) WITH ORDINALITY k(attnum, ord)
                       JOIN pg_attribute a ON a.attrelid = con.confrelid AND a.attnum = k.attnum
                       ORDER BY k.ord) END AS ref_columns,
               pg_get_constraintdef(con.oid) AS definition
        FROM pg_constraint con
        JOIN pg_class t ON t.oid = con.conrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        LEFT JOIN pg_class rt ON rt.oid = con.confrelid
        LEFT JOIN pg_namespace rn ON rn.oid = rt.relnamespace
        WHERE n.nspname IN ('public', 'rh_private') AND t.relname <> 'alembic_version'
          AND con.contype IN ('p', 'f', 'u')
        ORDER BY n.nspname, t.relname, con.contype, con.conname
    """)).mappings().all()

doc = {
    "postgres_version": version,
    "alembic_revision": revision,
    "columns": [dict(r) for r in columns],
    "constraints": [dict(r) for r in constraints],
}
out_path.write_text(json.dumps(doc, indent=2, default=str) + "\n", encoding="utf-8")
print("SCHEMA_COLUMNS", len(doc["columns"]), "columns", len(doc["constraints"]), "key_constraints")
