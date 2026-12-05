"""Public application catalog projections. No definitions or domain rows are selected."""

from typing import Literal

from sqlalchemy import text

from .contracts import Projection
from .query import model_row

HEAD = "0031_observatory_revision_read"
TABLES = {
    "application_evaluations": "Değerlendirici başına taslak veya yayımlanmış puan.",
    "applications": "Projenin bağlı fırsata başvurusu.",
    "audit_logs": "Eklemeli iş olayı ve denetim kaydı.",
    "budgets": "Proje bütçe tahsisi ve para birimi.",
    "expenses": "Bütçeye bağlı gider ve karar.",
    "mentor_sessions": "Danışman görüşmesi ve geri bildirim.",
    "milestones": "Proje kilometre taşı.",
    "opportunities": "Araştırma fırsatı ve başvuru penceresi.",
    "project_advisors": "Danışmanın proje ataması.",
    "project_members": "Proje üyeliği, rolü ve etkinlik dönemi.",
    "project_skills": "Projenin beceri ve kişi sayısı gereksinimi.",
    "projects": "Bağımsız veya bir fırsata bağlı proje.",
    "recommendation_profiles": "Açık rızaya dayalı öneri profili.",
    "research_resources": "Projeye bağlı DOI veya URL kaynağı.",
    "roles": "Uygulama rolü kataloğu.",
    "skills": "Kontrollü beceri kataloğu.",
    "tasks": "Proje görevi, atanan üye ve isteğe bağlı kilometre taşı.",
    "user_roles": "Kullanıcı ile uygulama rolü bağlantısı.",
    "user_skills": "Kullanıcının beceri düzeyi.",
    "users": "Kullanıcı hesabı sütun yapısı.",
}
ROLES = ("rh_app", "rh_authz", "rh_command", "rh_credential_owner", "rh_credential_reader",
         "rh_mask", "rh_observer", "rh_owner", "rh_recommend", "rh_report")
RETAINED = ("ix_rh011_tasks_project_updated", "ix_rh011_tasks_member_state",
            "ix_rh011_tasks_kanban", "ix_rh011_expense_budget_state")

class CatalogOverview(Projection):
    source: Literal["live_catalog"] = "live_catalog"
    postgres: str
    revision: str
    expected_head: str
    at_head: bool
    tables: int
    views: int
    procedures: int
    functions: int
    indexes: int
    primary_keys: int
    foreign_keys: int
    unique_constraints: int
    not_null: int
    checks: int
    constraint_triggers: int
    partial_unique_indexes: int
    rls_tables: int
    force_rls_tables: int


class CatalogColumn(Projection):
    name: str
    data_type: str
    nullable: bool
    primary_key: bool
    foreign_key: bool
    unique_single: bool


class CatalogTable(Projection):
    schema_name: Literal["public"] = "public"
    name: str
    description: str
    columns: list[CatalogColumn]
    rls: bool
    force_rls: bool


class CatalogConstraint(Projection):
    schema_name: Literal["public"] = "public"
    table_name: str
    name: str
    kind: Literal["PRIMARY KEY", "FOREIGN KEY", "UNIQUE", "NOT NULL", "CHECK", "CONSTRAINT TRIGGER"]
    columns: list[str]
    target_schema: Literal["public"] | None
    target_table: str | None
    target_columns: list[str]
    deferrable: bool
    initially_deferred: bool


class CatalogIndex(Projection):
    schema_name: Literal["public"] = "public"
    table_name: str
    name: str
    method: str
    columns: list[str | None]
    unique: bool
    primary: bool
    partial: bool
    valid: bool
    ready: bool
    bytes: int | None
    rh011_retained: bool


class CatalogParameter(Projection):
    data_type: str
    mode: str


class CatalogObject(Projection):
    schema_name: Literal["public"] = "public"
    name: str
    kind: Literal["procedure", "view", "function"]
    parameters: list[CatalogParameter]
    return_type: str | None
    security_definer: bool | None
    description: str
    module: str
    criterion: str


class CatalogPolicy(Projection):
    table_name: str
    name: str
    command: Literal["SELECT", "INSERT", "UPDATE", "DELETE", "ALL"]


class CatalogRole(Projection):
    name: str
    login: bool
    bypass_rls: bool


class CatalogSecurity(Projection):
    policies: list[CatalogPolicy]
    roles: list[CatalogRole]


class CatalogSnapshot(Projection):
    overview: CatalogOverview
    tables: list[CatalogTable]
    constraints: list[CatalogConstraint]
    indexes: list[CatalogIndex]
    objects: list[CatalogObject]
    security: CatalogSecurity


DOMAIN = """
WITH domain AS (
    SELECT c.oid, c.relname, c.relrowsecurity, c.relforcerowsecurity
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname = ANY(:tables)
)
"""

COLUMNS = DOMAIN + """
SELECT d.relname, d.relrowsecurity, d.relforcerowsecurity,
       a.attname AS name, pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
       NOT a.attnotnull AS nullable,
       EXISTS (SELECT FROM pg_catalog.pg_constraint k WHERE k.conrelid=d.oid
               AND k.contype='p' AND a.attnum=ANY(k.conkey)) AS primary_key,
       EXISTS (SELECT FROM pg_catalog.pg_constraint k WHERE k.conrelid=d.oid
               AND k.contype='f' AND a.attnum=ANY(k.conkey)) AS foreign_key,
       EXISTS (SELECT FROM pg_catalog.pg_index i WHERE i.indrelid=d.oid AND i.indisunique
               AND i.indisvalid AND i.indpred IS NULL AND i.indnkeyatts=1
               AND i.indkey[0]=a.attnum) AS unique_single
FROM domain d JOIN pg_catalog.pg_attribute a ON a.attrelid=d.oid
WHERE a.attnum > 0 AND NOT a.attisdropped
ORDER BY d.relname, a.attnum
"""

CONSTRAINTS = DOMAIN + """
SELECT d.relname AS table_name, k.conname AS name,
       CASE k.contype WHEN 'p' THEN 'PRIMARY KEY' WHEN 'f' THEN 'FOREIGN KEY'
            WHEN 'u' THEN 'UNIQUE' WHEN 'c' THEN 'CHECK' WHEN 't' THEN 'CONSTRAINT TRIGGER' END AS kind,
       ARRAY(SELECT a.attname FROM unnest(k.conkey) WITH ORDINALITY x(num, pos)
             JOIN pg_catalog.pg_attribute a ON a.attrelid=d.oid AND a.attnum=x.num ORDER BY x.pos) AS columns,
       CASE WHEN f.oid IS NOT NULL THEN 'public' END AS target_schema, f.relname AS target_table,
       ARRAY(SELECT a.attname FROM unnest(k.confkey) WITH ORDINALITY x(num, pos)
             JOIN pg_catalog.pg_attribute a ON a.attrelid=f.oid AND a.attnum=x.num ORDER BY x.pos) AS target_columns,
       k.condeferrable AS deferrable, k.condeferred AS initially_deferred
FROM domain d JOIN pg_catalog.pg_constraint k ON k.conrelid=d.oid
LEFT JOIN domain f ON f.oid=k.confrelid
WHERE k.contype IN ('p','f','u','c','t') AND (k.contype <> 'f' OR f.oid IS NOT NULL)
UNION ALL
SELECT d.relname, a.attname, 'NOT NULL', ARRAY[a.attname], NULL, NULL, ARRAY[]::name[], false, false
FROM domain d JOIN pg_catalog.pg_attribute a ON a.attrelid=d.oid
WHERE a.attnum > 0 AND NOT a.attisdropped AND a.attnotnull
ORDER BY 1, 3, 2
"""

INDEXES = DOMAIN + """
SELECT d.relname AS table_name, c.relname AS name, m.amname AS method,
       ARRAY(SELECT a.attname FROM unnest(i.indkey) WITH ORDINALITY x(num, pos)
             LEFT JOIN pg_catalog.pg_attribute a ON a.attrelid=d.oid AND a.attnum=x.num
             WHERE x.pos <= i.indnkeyatts ORDER BY x.pos) AS columns,
       i.indisunique AS "unique", i.indisprimary AS "primary", i.indpred IS NOT NULL AS partial,
       i.indisvalid AS valid, i.indisready AS ready, pg_catalog.pg_relation_size(c.oid) AS bytes,
       c.relname = ANY(:retained) AS rh011_retained
FROM domain d JOIN pg_catalog.pg_index i ON i.indrelid=d.oid
JOIN pg_catalog.pg_class c ON c.oid=i.indexrelid
JOIN pg_catalog.pg_am m ON m.oid=c.relam
ORDER BY d.relname, c.relname
"""

OBJECTS = """
SELECT p.proname AS name, CASE p.prokind WHEN 'p' THEN 'procedure' ELSE 'function' END AS kind,
       ARRAY(SELECT pg_catalog.format_type(t.oid, NULL)
             FROM unnest(coalesce(p.proallargtypes, p.proargtypes::oid[])) WITH ORDINALITY t(oid, pos)
             ORDER BY t.pos) AS types,
       coalesce(p.proargmodes::text[], array_fill(CAST('i' AS text), ARRAY[p.pronargs::int])) AS modes,
       CASE WHEN p.prokind='f' THEN pg_catalog.format_type(p.prorettype, NULL) END AS return_type,
       p.prosecdef AS security_definer
FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname='public' AND ((p.prokind='p' AND left(p.proname,3)='sp_')
                           OR (p.prokind='f' AND left(p.proname,3)='fn_'))
UNION ALL
SELECT c.relname, 'view', ARRAY[]::text[], ARRAY[]::text[], NULL,
       NOT coalesce('security_invoker=true' = ANY(c.reloptions), false)
FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='public' AND c.relkind='v' AND left(c.relname,2)='v_'
ORDER BY 2, 1, 3
"""

POLICIES = DOMAIN + """
SELECT d.relname AS table_name, p.polname AS name,
       CASE p.polcmd WHEN 'r' THEN 'SELECT' WHEN 'a' THEN 'INSERT' WHEN 'w' THEN 'UPDATE'
            WHEN 'd' THEN 'DELETE' WHEN '*' THEN 'ALL' END AS command
FROM domain d JOIN pg_catalog.pg_policy p ON p.polrelid=d.oid
ORDER BY d.relname, p.polname
"""

MODE = {"i": "IN", "o": "OUT", "b": "INOUT", "v": "VARIADIC", "t": "TABLE"}
OBJECT_CATEGORIES = {
    "procedure": ("Yetkili iş komutu", "İş akışları", "AC-06"),
    "function": ("Kanonik hesaplama", "Raporlar", "AC-08"),
    "view": ("Raporlama izdüşümü", "Raporlar", "AC-07"),
}
OBJECT_CONTEXT = {
    "sp_create_project": ("Yeni proje oluşturur.", "Projeler"),
    "sp_submit_application": ("Projeyi fırsata başvurur.", "Başvurular"),
    "sp_add_project_member": ("Projeye üye ekler.", "Ekip"),
    "sp_update_task_status": ("Görev durumunu günceller.", "Kanban"),
    "sp_approve_expense": ("Gider başvurusunu onaylar.", "Bütçe"),
    "v_project_progress": ("Projenin uygun ve tamamlanan görevlerini özetler.", "Analitik"),
    "v_project_budget_summary": ("Bütçe tahsisini ve giderleri özetler.", "Bütçe"),
    "v_project_success_stats": ("Başvuru ve yayımlanmış puan sonuçlarını özetler.", "Analitik"),
    "v_mentor_workload": ("Danışmanın görüşme ve atama yükünü gösterir.", "Mentor Merkezi"),
}


def snapshot(work):
    def select(sql, **params):
        return work.execute(text(sql), params).mappings()

    table_rows = {}
    for row in select(COLUMNS, tables=list(TABLES)):
        name = row["relname"]
        if name not in table_rows:
            table_rows[name] = CatalogTable(name=name, description=TABLES[name], columns=[],
                                            rls=row["relrowsecurity"], force_rls=row["relforcerowsecurity"])
        table_rows[name].columns.append(model_row(CatalogColumn, {
            key: row[key] for key in CatalogColumn.model_fields
        }))
    tables = list(table_rows.values())
    constraints = [model_row(CatalogConstraint, row) for row in select(CONSTRAINTS, tables=list(TABLES))]
    indexes = [model_row(CatalogIndex, row) for row in select(INDEXES, tables=list(TABLES), retained=list(RETAINED))]
    objects = []
    for row in select(OBJECTS):
        kind, name = row["kind"], row["name"]
        description, module, criterion = OBJECT_CATEGORIES[kind]
        description, module = OBJECT_CONTEXT.get(name, (description, module))
        objects.append(CatalogObject(name=name, kind=kind, return_type=row["return_type"],
                                     security_definer=row["security_definer"], description=description,
                                     module=module, criterion=criterion, parameters=[
                                         CatalogParameter(data_type=typ, mode=MODE[mode])
                                         for typ, mode in zip(row["types"], row["modes"], strict=True)
                                     ]))
    policies = [model_row(CatalogPolicy, row) for row in select(POLICIES, tables=list(TABLES))]
    roles = [model_row(CatalogRole, row) for row in select("""
        SELECT rolname AS name, rolcanlogin AS login, rolbypassrls AS bypass_rls
        FROM pg_catalog.pg_roles WHERE rolname = ANY(:names) ORDER BY rolname
    """, names=list(ROLES))]
    version = select("""
        SELECT pg_catalog.current_setting('server_version') AS postgres,
               version_num AS revision FROM public.alembic_version
    """).one()
    return CatalogSnapshot(overview=CatalogOverview(
        postgres=version["postgres"], revision=version["revision"], expected_head=HEAD,
        at_head=version["revision"] == HEAD, tables=len(tables),
        views=sum(row.kind == "view" for row in objects),
        functions=sum(row.kind == "function" for row in objects),
        procedures=sum(row.kind == "procedure" for row in objects), indexes=len(indexes),
        primary_keys=sum(row.kind == "PRIMARY KEY" for row in constraints),
        foreign_keys=sum(row.kind == "FOREIGN KEY" for row in constraints),
        unique_constraints=sum(row.kind == "UNIQUE" for row in constraints),
        not_null=sum(row.kind == "NOT NULL" for row in constraints),
        checks=sum(row.kind == "CHECK" for row in constraints),
        constraint_triggers=sum(row.kind == "CONSTRAINT TRIGGER" for row in constraints),
        partial_unique_indexes=sum(row.partial and row.unique for row in indexes),
        rls_tables=sum(row.rls for row in tables), force_rls_tables=sum(row.force_rls for row in tables),
    ), tables=tables, constraints=constraints, indexes=indexes, objects=objects,
        security=CatalogSecurity(policies=policies, roles=roles))
