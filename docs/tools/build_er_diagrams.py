"""Generate exact ER diagrams, a cardinality table and a verification report from live catalog metadata.

Input:  docs/evidence/RH-027/schema-columns.json (extract_schema_columns.py, live PostgreSQL 18.6)
Output: docs/delivery/diagrams/03-er-full-20-tables.mmd, 03b-er-private-consent.mmd,
        04a..04d module diagrams, ER_CARDINALITY.md, docs/evidence/RH-027/er-verification.json
"""

import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[2]
meta = json.loads((root / "docs" / "evidence" / "RH-027" / "schema-columns.json").read_text(encoding="utf-8"))
diag = root / "docs" / "delivery" / "diagrams"

cols: dict[tuple[str, str], list[dict]] = {}
for c in meta["columns"]:
    cols.setdefault((c["schema_name"], c["table_name"]), []).append(c)

pub_tables = sorted(t for (s, t) in cols if s == "public")
priv_tables = sorted(t for (s, t) in cols if s == "rh_private")
assert len(pub_tables) == 20, pub_tables
assert priv_tables == ["recommendation_consent_events"], priv_tables

pk: dict[tuple[str, str], list[str]] = {}
uq: dict[tuple[str, str], list[list[str]]] = {}
fks = []
for k in meta["constraints"]:
    key = (k["schema_name"], k["table_name"])
    if k["contype"] == "p":
        pk[key] = k["columns"]
    elif k["contype"] == "u":
        uq.setdefault(key, []).append(k["columns"])
    elif k["contype"] == "f":
        fks.append(k)

pub_fks = [f for f in fks if f["schema_name"] == "public"]
priv_fks = [f for f in fks if f["schema_name"] == "rh_private"]
assert len(pub_fks) == 30, len(pub_fks)
assert all(f["ref_schema"] == "public" for f in pub_fks)


def san(t: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", t).strip("_")


def attr_block(schema: str, table: str) -> list[str]:
    key = (schema, table)
    fk_cols = {c for f in fks if (f["schema_name"], f["table_name"]) == key for c in f["columns"]}
    uq_single = {c[0] for c in uq.get(key, []) if len(c) == 1}
    lines = []
    ent = table if schema == "public" else f"{schema}_{table}"
    lines.append(f"    {ent} {{")
    for c in cols[key]:
        tags = []
        if c["column_name"] in pk.get(key, []):
            tags.append("PK")
        if c["column_name"] in fk_cols:
            tags.append("FK")
        if c["column_name"] in uq_single:
            tags.append("UK")
        tag = (" " + ",".join(tags)) if tags else ""
        null_note = ' "nullable"' if c["nullable"] else ""
        lines.append(f"        {san(c['data_type'])} {c['column_name']}{tag}{null_note}")
    lines.append("    }")
    return lines


def relation(f: dict) -> tuple[str, str, str, str, bool, bool]:
    key = (f["schema_name"], f["table_name"])
    nullable = any(
        next(c for c in cols[key] if c["column_name"] == name)["nullable"] for name in f["columns"]
    )
    fk_set = set(f["columns"])
    one_to_one = (set(pk.get(key, [])) == fk_set) or any(set(u) == fk_set for u in uq.get(key, []))
    parent_side = "|o" if nullable else "||"
    child_side = "o|" if one_to_one else "o{"
    parent_card = "0..1" if nullable else "1"
    child_card = "0..1" if one_to_one else "0..N"
    return parent_side, child_side, parent_card, child_card, nullable, one_to_one


def ent(schema: str, table: str) -> str:
    return table if schema == "public" else f"{schema}_{table}"


def rel_line(f: dict) -> str:
    ps, cs, *_ = relation(f)
    label = ",".join(f["columns"]) + (" -> " + ",".join(f["ref_columns"]))
    return f'    {ent(f["ref_schema"], f["ref_table"])} {ps}--{cs} {ent(f["schema_name"], f["table_name"])} : "{label}"'


# Full diagram (20 public tables, 30 FKs, all columns)
full = ["erDiagram", "    %% Generated from live PostgreSQL catalog (docs/tools/build_er_diagrams.py)."]
for t in pub_tables:
    full += attr_block("public", t)
full += [rel_line(f) for f in pub_fks]
(diag / "03-er-full-20-tables.mmd").write_text("\n".join(full) + "\n", encoding="utf-8")

# Private consent table shown separately (not part of the 20 public domain tables)
priv = ["erDiagram", "    %% rh_private.recommendation_consent_events is NOT one of the 20 public domain tables."]
priv += attr_block("rh_private", "recommendation_consent_events")
priv += attr_block("public", "users")
priv += [rel_line(f) for f in priv_fks]
(diag / "03b-er-private-consent.mmd").write_text("\n".join(priv) + "\n", encoding="utf-8")

modules = {
    "04a-er-identity-skills": ["users", "roles", "user_roles", "skills", "user_skills", "recommendation_profiles"],
    "04b-er-projects-work": ["opportunities", "projects", "project_members", "project_skills", "project_advisors", "milestones", "tasks"],
    "04c-er-applications-finance": ["applications", "application_evaluations", "budgets", "expenses"],
    "04d-er-library-mentoring-audit": ["research_resources", "mentor_sessions", "audit_logs"],
}
assert sorted(t for ts in modules.values() for t in ts) == pub_tables
for name, tables in modules.items():
    lines = ["erDiagram", f"    %% Module: {name} (exact columns; foreign targets outside the module appear as stubs)"]
    stubs = set()
    mod_fks = [f for f in pub_fks if f["table_name"] in tables]
    for t in tables:
        lines += attr_block("public", t)
    for f in mod_fks:
        if f["ref_table"] not in tables:
            stubs.add(f["ref_table"])
    for s in sorted(stubs):
        lines += [f"    {s} {{", "        string see_full_diagram", "    }"]
    lines += [rel_line(f) for f in mod_fks]
    (diag / f"{name}.mmd").write_text("\n".join(lines) + "\n", encoding="utf-8")
(diag / "04-er-submodules.mmd").unlink(missing_ok=True)

# Cardinality table
md = [
    "# ER Kardinalite ve Zorunluluk Tablosu (Canlı Katalogdan Üretilmiş)",
    "",
    "`docs/tools/build_er_diagrams.py` tarafından PostgreSQL `18.6` (`0032_secure_administration`) kataloğundan üretilmiştir. Üst taraf: FK sütunlarının tamamı `NOT NULL` ise zorunlu (`1`), herhangi biri `NULL` kabul ediyorsa isteğe bağlı (`0..1`; PostgreSQL `MATCH SIMPLE` ile bileşik FK'de bir sütun `NULL` ise kısıt denetlenmez). Alt taraf: FK sütun kümesi PK veya `UNIQUE` ile aynıysa en çok bir (`0..1`), değilse çok (`0..N`). Kısmi UNIQUE indeksler (ör. DOI) burada bire-bir sınırı sayılmaz.",
    "",
    "| # | Alt tablo | FK sütunları | Üst tablo | Üst sütunlar | Üst kardinalite | Alt kardinalite | FK `NULL` kabul eder | PK/UNIQUE ile bire-bir |",
    "| ---: | --- | --- | --- | --- | --- | --- | --- | --- |",
]
verification_rows = []
for i, f in enumerate(sorted(pub_fks, key=lambda x: (x["table_name"], x["conname"])), 1):
    ps, cs, pc, cc, nullable, one = relation(f)
    md.append(
        f"| {i} | `{f['table_name']}` | `{', '.join(f['columns'])}` | `{f['ref_table']}` | `{', '.join(f['ref_columns'])}` | {pc} | {cc} | {'Evet' if nullable else 'Hayır'} | {'Evet' if one else 'Hayır'} |"
    )
    verification_rows.append({"table": f["table_name"], "fk_columns": f["columns"], "ref_table": f["ref_table"], "parent_cardinality": pc, "child_cardinality": cc, "nullable": nullable, "one_to_one": one})
md += [
    "",
    "## Özel şema (20 `public` alan tablosuna dahil değildir)",
    "",
    "| Tablo | FK sütunları | Üst tablo | Üst kardinalite | Alt kardinalite |",
    "| --- | --- | --- | --- | --- |",
]
for f in priv_fks:
    ps, cs, pc, cc, nullable, one = relation(f)
    md.append(f"| `rh_private.{f['table_name']}` | `{', '.join(f['columns'])}` | `{f['ref_table']}` | {pc} | {cc} |")
(diag / "ER_CARDINALITY.md").write_text("\n".join(md) + "\n", encoding="utf-8")

# Machine verification: every table with all its columns and every FK present in the full diagram
full_text = (diag / "03-er-full-20-tables.mmd").read_text(encoding="utf-8")
missing_tables = [t for t in pub_tables if f"    {t} {{" not in full_text]
missing_cols = [(t, c["column_name"]) for t in pub_tables for c in cols[("public", t)] if f" {c['column_name']}" not in full_text]
missing_fks = [f["conname"] for f in pub_fks if rel_line(f) not in full_text]
report = {
    "postgres_version": meta["postgres_version"],
    "alembic_revision": meta["alembic_revision"],
    "public_tables": len(pub_tables),
    "public_columns": sum(len(cols[("public", t)]) for t in pub_tables),
    "public_foreign_keys": len(pub_fks),
    "private_tables": priv_tables,
    "private_foreign_keys": len(priv_fks),
    "missing_tables": missing_tables,
    "missing_columns": missing_cols,
    "missing_foreign_keys": missing_fks,
    "nullable_foreign_keys": sorted(f"{r['table']}({','.join(r['fk_columns'])})" for r in verification_rows if r["nullable"]),
    "one_to_one_foreign_keys": sorted(f"{r['table']}({','.join(r['fk_columns'])})" for r in verification_rows if r["one_to_one"]),
    "verified": not (missing_tables or missing_cols or missing_fks),
}
(root / "docs" / "evidence" / "RH-027" / "er-verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print("ER_VERIFIED", report["verified"], "tables", report["public_tables"], "columns", report["public_columns"], "fks", report["public_foreign_keys"], "private_fks", report["private_foreign_keys"])
print("NULLABLE_FKS", report["nullable_foreign_keys"])
print("ONE_TO_ONE", report["one_to_one_foreign_keys"])
assert report["verified"]
