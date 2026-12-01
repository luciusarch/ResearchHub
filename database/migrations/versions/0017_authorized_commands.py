"""Route five business CALLs through a non-login, RLS-bound command owner."""

from pathlib import Path
from runpy import run_path

from alembic import op

revision = "0017_authorized_commands"
down_revision = "0016_row_security"
branch_labels = None
depends_on = None

PROCEDURES = (
    "sp_create_project(text, text, timestamptz, timestamptz, bigint, integer)",
    "sp_submit_application(bigint)",
    "sp_add_project_member(bigint, bigint)",
    "sp_update_task_status(bigint, text, text)",
    "sp_approve_expense(bigint)",
)

HELPERS = (
    "rh006_actor_id(boolean)",
    "rh006_has_role(bigint, text[], boolean)",
    "rh006_lock_led_project(bigint, bigint)",
    "rh004_lock_team(bigint)",
    "rh004_assert_team_capacity(bigint)",
    "rh004_assert_active_leader(bigint)",
    "rh004_lock_work_project(bigint, text)",
    "rh004_assert_budget_limit(bigint, numeric)",
)

TRIGGERS = (
    "rh004_guard_project()",
    "rh004_lock_membership_write()",
    "rh004_check_membership_capacity()",
    "rh004_guard_task()",
    "rh004_guard_expense()",
    "rh004_guard_application()",
)

# Deferred functions run with the caller's effective identity at COMMIT
# unless they carry their own restricted execution owner.
DEFERRED = (
    "rh004_check_required_leader()",
    "rh004_validate_relationship_activity()",
    "rh004_verify_expense_total()",
)

READ = {
    "roles": "id, code",
    "users": "id, is_active",
    "user_roles": "user_id, role_id",
    "opportunities": "id, coordinator_id, status, opens_at, closes_at, max_team_size",
    "projects": "id, opportunity_id, status, independent_team_limit, starts_at",
    "project_members": "project_id, user_id, member_role, ended_at",
    "project_advisors": "project_id, advisor_id, ended_at",
    "tasks": "id, project_id, assignee_id, status, completed_at",
    "mentor_sessions": "project_id, advisor_id, status",
    "budgets": "id, project_id, allocated_amount",
    "expenses": "id, budget_id, requester_id, status, amount, submitted_at",
    "applications": "id, project_id, opportunity_id",
}

ACTOR = "rh_private.actor_id()"
LEADS = "rh_private.member_of(project_id, true)"

INSERT = {
    "projects": (
        "opportunity_id, created_by, title, summary, starts_at, target_end_at, status, independent_team_limit, created_at",
        f"created_by = {ACTOR} AND status = 'planning'",
    ),
    "project_members": (
        "project_id, user_id, member_role, joined_at",
        f"ended_at IS NULL AND ((member_role = 'leader' AND user_id = {ACTOR})"
        f" OR (member_role = 'member' AND {LEADS}))",
    ),
    "applications": (
        "project_id, opportunity_id, submitted_by, submitted_at, status",
        f"submitted_by = {ACTOR} AND status = 'submitted' AND {LEADS}",
    ),
    "audit_logs": (
        "actor_id, action, entity_type, entity_id, occurred_at, old_data, new_data",
        f"actor_id = {ACTOR} AND action IN ("
        "'project_created', 'application_submitted', 'member_added', 'task_status_changed', 'expense_approved')",
    ),
}

# A PostgreSQL row lock needs UPDATE on at least one column and an UPDATE
# policy. The lock-only relations reject all writes through WITH CHECK.
UPDATE = {
    "roles": ("id", "false"),
    "users": ("id", "false"),
    "user_roles": ("user_id", "false"),
    "opportunities": ("id", "false"),
    "projects": ("id", "false"),
    "budgets": ("id", "false"),
    "project_members": ("member_role, ended_at", f"ended_at IS NULL AND member_role = 'member' AND {LEADS}"),
    "tasks": (
        "status, updated_at, completed_at",
        f"{LEADS} OR (assignee_id = {ACTOR} AND rh_private.member_of(project_id, false))",
    ),
    "expenses": ("status, decided_by, decided_at", f"decided_by = {ACTOR} AND status = 'approved'"),
}

SCOPE_HELPERS = ("rh_private.actor_id()", "rh_private.member_of(bigint, boolean)")


# Check discoverability before waiting for a row lock. The historical
# post-lock checks still distinguish a visible opportunity that closes in flight.
CREATE_PROJECT_SCOPE = """
    IF opportunity_id IS NOT NULL THEN
"""
CREATE_PROJECT_SCOPED = """
    IF opportunity_id IS NOT NULL THEN
        IF NOT EXISTS (
            SELECT FROM public.opportunities AS o
            WHERE o.id = sp_create_project.opportunity_id AND (
                (o.coordinator_id = actor AND public.rh006_has_role(actor, ARRAY['coordinator']))
                OR (is_student AND o.status = 'open'
                    AND o.opens_at <= statement_timestamp() AND statement_timestamp() < o.closes_at)
            )
        ) THEN
            RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Opportunity scope is not accessible';
        END IF;
"""


def set_project_creation(*, authorized: bool) -> None:
    historical = run_path(str(Path(__file__).with_name("0012_business_procedures.py")))["CREATE_PROJECT"]
    if authorized:
        if historical.count(CREATE_PROJECT_SCOPE) != 1:
            raise ValueError("Unexpected historical project creation definition")
        historical = historical.replace(CREATE_PROJECT_SCOPE, CREATE_PROJECT_SCOPED)
    op.execute(historical.replace("CREATE PROCEDURE", "CREATE OR REPLACE PROCEDURE", 1))


def upgrade() -> None:
    set_project_creation(authorized=True)
    op.execute("GRANT USAGE ON SCHEMA public, rh_private TO rh_command")
    op.execute(f"GRANT EXECUTE ON FUNCTION {', '.join(SCOPE_HELPERS)} TO rh_command")
    for table, columns in READ.items():
        op.execute(f"GRANT SELECT ({columns}) ON public.{table} TO rh_command")
        op.execute(f"CREATE POLICY rh_command_read ON public.{table} FOR SELECT TO rh_command USING (true)")
    for table, (columns, check) in INSERT.items():
        op.execute(f"GRANT INSERT ({columns}) ON public.{table} TO rh_command")
        op.execute(f"CREATE POLICY rh_command_insert ON public.{table} FOR INSERT TO rh_command WITH CHECK ({check})")
    for table, (columns, check) in UPDATE.items():
        op.execute(f"GRANT UPDATE ({columns}) ON public.{table} TO rh_command")
        op.execute(
            f"CREATE POLICY rh_command_update ON public.{table} FOR UPDATE TO rh_command "
            f"USING (true) WITH CHECK ({check})"
        )

    op.execute("GRANT EXECUTE ON FUNCTION public.rh004_require_read_committed() TO rh_command")
    for helper in HELPERS:
        op.execute(f"GRANT EXECUTE ON FUNCTION public.{helper} TO rh_command")
    for function in (*HELPERS, *TRIGGERS, *DEFERRED):
        op.execute(f"ALTER FUNCTION public.{function} SET row_security = on")
    for function in DEFERRED:
        op.execute(f"ALTER FUNCTION public.{function} OWNER TO rh_command")
        op.execute(f"ALTER FUNCTION public.{function} SECURITY DEFINER")

    for procedure in PROCEDURES:
        op.execute(f"ALTER PROCEDURE public.{procedure} OWNER TO rh_command")
        op.execute(f"ALTER PROCEDURE public.{procedure} SECURITY DEFINER")
        op.execute(f"ALTER PROCEDURE public.{procedure} SET row_security = on")
        op.execute(f"GRANT EXECUTE ON PROCEDURE public.{procedure} TO rh_app")


def downgrade() -> None:
    for procedure in reversed(PROCEDURES):
        op.execute(f"REVOKE EXECUTE ON PROCEDURE public.{procedure} FROM rh_app")
        op.execute(f"ALTER PROCEDURE public.{procedure} SET row_security = off")
        op.execute(f"ALTER PROCEDURE public.{procedure} SECURITY INVOKER")
        op.execute(f"ALTER PROCEDURE public.{procedure} OWNER TO rh_owner")
    set_project_creation(authorized=False)
    for function in reversed(DEFERRED):
        op.execute(f"ALTER FUNCTION public.{function} SECURITY INVOKER")
        op.execute(f"ALTER FUNCTION public.{function} OWNER TO rh_owner")
    for function in reversed((*HELPERS, *TRIGGERS, *DEFERRED)):
        op.execute(f"ALTER FUNCTION public.{function} SET row_security = off")
    for helper in reversed(HELPERS):
        op.execute(f"REVOKE EXECUTE ON FUNCTION public.{helper} FROM rh_command")
    op.execute("REVOKE EXECUTE ON FUNCTION public.rh004_require_read_committed() FROM rh_command")

    for table, (columns, _) in reversed(UPDATE.items()):
        op.execute(f"DROP POLICY rh_command_update ON public.{table}")
        op.execute(f"REVOKE UPDATE ({columns}) ON public.{table} FROM rh_command")
    for table, (columns, _) in reversed(INSERT.items()):
        op.execute(f"DROP POLICY rh_command_insert ON public.{table}")
        op.execute(f"REVOKE INSERT ({columns}) ON public.{table} FROM rh_command")
    for table, columns in reversed(READ.items()):
        op.execute(f"DROP POLICY rh_command_read ON public.{table}")
        op.execute(f"REVOKE SELECT ({columns}) ON public.{table} FROM rh_command")
    op.execute(f"REVOKE EXECUTE ON FUNCTION {', '.join(SCOPE_HELPERS)} FROM rh_command")
    op.execute("REVOKE USAGE ON SCHEMA public, rh_private FROM rh_command")
