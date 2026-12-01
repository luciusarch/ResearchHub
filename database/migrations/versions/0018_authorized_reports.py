"""Expose complete actor-scoped reports through an independent read-only owner."""

from pathlib import Path
from runpy import run_path

from alembic import op

revision = "0018_authorized_reports"
down_revision = "0017_authorized_commands"
branch_labels = None
depends_on = None

REPORTS = (
    "v_project_progress",
    "v_student_skills",
    "v_team_workload",
    "v_active_opportunities",
    "v_mentor_workload",
    "v_project_budget_summary",
    "v_project_success_stats",
)

WORK = "rh_private.project_access(project_id, 'work')"
FINANCE = "rh_private.project_access(project_id, 'finance')"
SUCCESS = "rh_private.project_access(project_id, 'success')"
COORDINATION = "rh_private.project_access(project_id, 'coordination')"
ACTOR = "rh_private.actor_id()"
ADVISORY = f"(advisor_id = {ACTOR} AND rh_private.has_role('advisor')) OR {COORDINATION}"
MAINTENANCE = "rh_private.maintenance_context()"

SOURCE_READ = {
    "projects": ("id", "rh_private.project_access(id, 'work')"),
    "tasks": ("project_id, assignee_id, status", WORK),
    "users": ("id, is_active", f"id = {ACTOR}"),
    "roles": ("id, code", f"{ACTOR} IS NOT NULL"),
    "user_roles": ("user_id, role_id", f"user_id = {ACTOR}"),
    "user_skills": ("user_id, skill_id, proficiency", f"user_id = {ACTOR}"),
    "skills": ("id, label", f"{ACTOR} IS NOT NULL"),
    "project_members": ("project_id, user_id, ended_at", WORK),
    "opportunities": (
        "id, title, organizer, category, max_team_size, status, opens_at, closes_at",
        "rh_private.has_role('student') OR rh_private.has_role('coordinator')",
    ),
    "project_advisors": ("project_id, advisor_id, ended_at", ADVISORY),
    "mentor_sessions": ("project_id, advisor_id, status, scheduled_at", ADVISORY),
    "budgets": ("id, project_id, currency, allocated_amount", FINANCE),
    "expenses": ("budget_id, status, amount", "rh_private.report_budget(budget_id)"),
    "applications": ("id, project_id, status", SUCCESS),
    "application_evaluations": (
        "application_id, score, published_at",
        "published_at IS NOT NULL AND (rh_private.report_application(application_id) OR "
        f"{MAINTENANCE})",
    ),
}

REPORT_HELPERS = (
    ("maintenance_context()", """
        CREATE FUNCTION rh_private.maintenance_context() RETURNS boolean
        LANGUAGE sql STABLE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        RETURN EXISTS (
            SELECT FROM pg_catalog.pg_roles
            WHERE rolsuper AND rolname::text =
                CASE current_setting('role') WHEN 'none' THEN session_user::text
                     ELSE current_setting('role') END
        )
    """),
    ("report_budget(bigint)", """
        CREATE FUNCTION rh_private.report_budget(budget bigint) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN EXISTS (
            SELECT FROM public.budgets AS b
            WHERE b.id = budget AND rh_private.project_access(b.project_id, 'finance')
        )
    """),
    ("report_application(bigint)", """
        CREATE FUNCTION rh_private.report_application(application bigint) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN EXISTS (
            SELECT FROM public.applications AS a
            WHERE a.id = application AND rh_private.project_access(a.project_id, 'success')
        )
    """),
)
SCOPE_HELPERS = ("actor_id()", "has_role(text)", "project_access(bigint, text)")

BUDGET_GUARD = """
        -- RH-009 must prove complete expense visibility before exposing balances under RLS.
        WHERE NOT pg_catalog.row_security_active('public.expenses'::pg_catalog.regclass)
"""
PROGRESS_GUARD = """
              AND NOT pg_catalog.row_security_active('public.tasks'::pg_catalog.regclass)
"""
SUCCESS_GUARD = """
              AND NOT pg_catalog.row_security_active('public.applications'::pg_catalog.regclass)
              AND NOT pg_catalog.row_security_active('public.application_evaluations'::pg_catalog.regclass)
"""


def replace_once(sql: str, old: str, new: str) -> str:
    if sql.count(old) != 1:
        raise ValueError("Unexpected historical reporting definition")
    return sql.replace(old, new)


def set_reporting_objects(*, authorized: bool) -> None:
    # Read immutable revision definitions to preserve exact column types,
    # canonical arithmetic and the historical downgrade contract.
    versions = Path(__file__).parent
    views = run_path(str(versions / "0013_reporting_views.py"))["VIEWS"]
    functions = run_path(str(versions / "0014_business_functions.py"))["FUNCTIONS"]
    for name in REPORTS:
        query = views[name]
        if authorized and name == "v_project_budget_summary":
            query = replace_once(query, BUDGET_GUARD, "\n")
        elif authorized and name == "v_project_success_stats":
            query += f"WHERE rh_private.project_access(p.id, 'success') OR {MAINTENANCE}"
        op.execute(f"CREATE OR REPLACE VIEW public.{name} AS {query}")
        if authorized:
            op.execute(f"ALTER VIEW public.{name} SET (security_invoker = false, security_barrier = true)")
            op.execute(f"ALTER VIEW public.{name} OWNER TO rh_report")
            op.execute(f"GRANT SELECT ON public.{name} TO rh_app")
        else:
            op.execute(f"REVOKE SELECT ON public.{name} FROM rh_app")
            op.execute(f"ALTER VIEW public.{name} OWNER TO rh_owner")
            op.execute(f"ALTER VIEW public.{name} RESET (security_barrier)")
            op.execute(f"ALTER VIEW public.{name} SET (security_invoker = true)")
    for signature, definition in functions:
        if signature == "fn_mask_email(text)":
            continue
        if authorized and signature == "fn_calculate_project_progress(bigint)":
            definition = replace_once(definition, PROGRESS_GUARD, "\n")
        elif authorized and signature == "fn_calculate_project_eval_score(bigint)":
            definition = replace_once(definition, SUCCESS_GUARD, "\n")
        op.execute(definition.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1))
        if authorized:
            op.execute(f"GRANT EXECUTE ON FUNCTION public.{signature} TO rh_app")
        else:
            op.execute(f"REVOKE EXECUTE ON FUNCTION public.{signature} FROM rh_app")


def upgrade() -> None:
    op.execute("GRANT USAGE ON SCHEMA public, rh_private TO rh_report")
    for signature in SCOPE_HELPERS:
        op.execute(f"GRANT EXECUTE ON FUNCTION rh_private.{signature} TO rh_report")
    for signature, definition in REPORT_HELPERS:
        op.execute(definition)
        op.execute(f"REVOKE EXECUTE ON FUNCTION rh_private.{signature} FROM PUBLIC")
        op.execute(f"ALTER FUNCTION rh_private.{signature} OWNER TO rh_authz")
        # Policy evaluation checks EXECUTE as the caller, even though the
        # view owner supplies table privileges. No private schema USAGE.
        op.execute(f"GRANT EXECUTE ON FUNCTION rh_private.{signature} TO rh_report, rh_app")
    for table, (columns, scope) in SOURCE_READ.items():
        # The published-score policy includes its own maintenance clause so
        # even that path cannot read unpublished source scores.
        if table != "application_evaluations":
            scope = f"({scope}) OR {MAINTENANCE}"
        op.execute(f"GRANT SELECT ({columns}) ON public.{table} TO rh_report")
        op.execute(f"CREATE POLICY rh_report_read ON public.{table} FOR SELECT TO rh_report USING ({scope})")

    set_reporting_objects(authorized=True)
    op.execute("""
        CREATE VIEW rh_observation.authorization_inventory WITH (security_barrier = true) AS
        SELECT c.relname::text AS relation_name, c.relrowsecurity AS row_security,
               c.relforcerowsecurity AS force_row_security
        FROM pg_catalog.pg_class AS c JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
          AND c.relname IN (
            'roles', 'users', 'user_roles', 'skills', 'user_skills', 'opportunities', 'projects',
            'project_members', 'project_skills', 'project_advisors', 'milestones', 'tasks',
            'research_resources', 'mentor_sessions', 'budgets', 'expenses', 'applications',
            'application_evaluations', 'audit_logs', 'recommendation_profiles'
          )
    """)
    op.execute("ALTER VIEW rh_observation.authorization_inventory OWNER TO rh_owner")
    op.execute("REVOKE ALL ON rh_observation.authorization_inventory FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA rh_observation TO rh_observer")
    op.execute("GRANT SELECT ON rh_observation.authorization_inventory TO rh_observer")


def downgrade() -> None:
    op.execute("DROP VIEW rh_observation.authorization_inventory")
    op.execute("REVOKE USAGE ON SCHEMA rh_observation FROM rh_observer")
    set_reporting_objects(authorized=False)
    for table, (columns, _) in reversed(SOURCE_READ.items()):
        op.execute(f"DROP POLICY rh_report_read ON public.{table}")
        op.execute(f"REVOKE SELECT ({columns}) ON public.{table} FROM rh_report")
    for signature, _ in reversed(REPORT_HELPERS):
        op.execute(f"DROP FUNCTION rh_private.{signature}")
    for signature in reversed(SCOPE_HELPERS):
        op.execute(f"REVOKE EXECUTE ON FUNCTION rh_private.{signature} FROM rh_report")
    op.execute("REVOKE USAGE ON SCHEMA public, rh_private FROM rh_report")
