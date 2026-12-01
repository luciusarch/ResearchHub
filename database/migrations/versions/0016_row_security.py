"""Install actor resolution, access scopes and forced row-level security."""

from alembic import op

revision = "0016_row_security"
down_revision = "0015_authorization_roles"
branch_labels = None
depends_on = None

TABLES = (
    "roles", "users", "user_roles", "skills", "user_skills", "opportunities", "projects",
    "project_members", "project_skills", "project_advisors", "milestones", "tasks",
    "research_resources", "mentor_sessions", "budgets", "expenses", "applications",
    "application_evaluations", "audit_logs", "recommendation_profiles",
)

SCOPE_COLUMNS = {
    "users": "id, is_active",
    "roles": "id, code",
    "user_roles": "user_id, role_id",
    "opportunities": "id, coordinator_id",
    "projects": "id, opportunity_id",
    "project_members": "project_id, user_id, member_role, ended_at",
    "project_advisors": "project_id, advisor_id, ended_at",
    "applications": "id, project_id",
    "application_evaluations": "application_id, evaluator_id",
    "budgets": "id, project_id",
}

HELPERS = (
    ("actor_id()", """
        CREATE FUNCTION rh_private.actor_id() RETURNS bigint
        LANGUAGE plpgsql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        AS $body$
        DECLARE
            raw_id text := current_setting('researchhub.actor_id', true);
            actor bigint;
        BEGIN
            IF raw_id IS NULL OR raw_id COLLATE pg_catalog."C" !~ '^[1-9][0-9]{0,18}$'
               OR (length(raw_id) = 19 AND raw_id COLLATE pg_catalog."C" > '9223372036854775807')
            THEN
                RETURN NULL;
            END IF;
            SELECT u.id INTO actor
            FROM public.users AS u WHERE u.id = raw_id::bigint AND u.is_active;
            RETURN actor;
        END
        $body$
    """),
    ("has_role(text)", """
        CREATE FUNCTION rh_private.has_role(role_code text) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN EXISTS (
            SELECT FROM public.user_roles AS ur JOIN public.roles AS r ON r.id = ur.role_id
            WHERE ur.user_id = rh_private.actor_id() AND r.code = role_code
        )
    """),
    ("coordinator_of(bigint)", """
        CREATE FUNCTION rh_private.coordinator_of(opportunity bigint) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN rh_private.has_role('coordinator') AND EXISTS (
            SELECT FROM public.opportunities AS o
            WHERE o.id = opportunity AND o.coordinator_id = rh_private.actor_id()
        )
    """),
    ("member_of(bigint, boolean)", """
        CREATE FUNCTION rh_private.member_of(project bigint, leader_only boolean) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN EXISTS (
            SELECT FROM public.project_members AS m
            WHERE m.project_id = project AND m.user_id = rh_private.actor_id()
              AND m.ended_at IS NULL AND (NOT leader_only OR m.member_role = 'leader')
        )
    """),
    ("advisor_of(bigint)", """
        CREATE FUNCTION rh_private.advisor_of(project bigint) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN rh_private.has_role('advisor') AND EXISTS (
            SELECT FROM public.project_advisors AS a
            WHERE a.project_id = project AND a.advisor_id = rh_private.actor_id() AND a.ended_at IS NULL
        )
    """),
    ("project_access(bigint, text)", """
        CREATE FUNCTION rh_private.project_access(project bigint, capability text) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN CASE capability
            WHEN 'work' THEN rh_private.member_of(project, false) OR rh_private.advisor_of(project)
                OR EXISTS (
                    SELECT FROM public.projects AS p
                    WHERE p.id = project AND rh_private.coordinator_of(p.opportunity_id)
                )
            WHEN 'finance' THEN rh_private.member_of(project, true) OR EXISTS (
                SELECT FROM public.projects AS p
                WHERE p.id = project AND rh_private.coordinator_of(p.opportunity_id)
            )
            WHEN 'success' THEN rh_private.member_of(project, true) OR EXISTS (
                SELECT FROM public.projects AS p
                WHERE p.id = project AND rh_private.coordinator_of(p.opportunity_id)
            )
            WHEN 'coordination' THEN EXISTS (
                SELECT FROM public.projects AS p
                WHERE p.id = project AND rh_private.coordinator_of(p.opportunity_id)
            )
            ELSE false
        END
    """),
    ("assigned_evaluator(bigint)", """
        CREATE FUNCTION rh_private.assigned_evaluator(application bigint) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN rh_private.has_role('evaluator') AND EXISTS (
            SELECT FROM public.application_evaluations AS e
            WHERE e.application_id = application AND e.evaluator_id = rh_private.actor_id()
        )
    """),
    ("own_expense(bigint, bigint)", """
        CREATE FUNCTION rh_private.own_expense(budget bigint, requester bigint) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        SET row_security = on
        RETURN EXISTS (
            SELECT FROM public.budgets AS b
            WHERE b.id = budget AND (
                rh_private.project_access(b.project_id, 'coordination')
                OR (requester = rh_private.actor_id() AND rh_private.member_of(b.project_id, false))
            )
        )
    """),
)

ACTOR = "rh_private.actor_id()"
WORK = "rh_private.project_access(project_id, 'work')"
COORDINATION = "rh_private.project_access(project_id, 'coordination')"

APP_READ = {
    "roles": ("id, code", f"{ACTOR} IS NOT NULL"),
    "skills": ("id, code, label", f"{ACTOR} IS NOT NULL"),
    "users": ("id, display_name, is_active, created_at", f"id = {ACTOR}"),
    "user_roles": ("user_id, role_id", f"user_id = {ACTOR}"),
    "user_skills": ("user_id, skill_id, proficiency", f"user_id = {ACTOR}"),
    "opportunities": (
        "id, coordinator_id, title, organizer, category, eligibility_text, opens_at, closes_at, status, max_team_size",
        "rh_private.coordinator_of(id)",
    ),
    "projects": (
        "id, opportunity_id, created_by, title, summary, starts_at, target_end_at, status, independent_team_limit, created_at",
        "rh_private.project_access(id, 'work')",
    ),
    "project_members": ("project_id, user_id, member_role, joined_at, ended_at", f"ended_at IS NULL AND {WORK}"),
    "project_skills": ("project_id, skill_id, required_level, required_count", WORK),
    "project_advisors": ("project_id, advisor_id, assigned_at, ended_at", f"ended_at IS NULL AND {WORK}"),
    "milestones": ("id, project_id, title, due_at, status", WORK),
    "tasks": (
        "id, project_id, milestone_id, assignee_id, title, priority, status, due_at, completed_at, updated_at",
        f"{COORDINATION} OR rh_private.advisor_of(project_id) OR rh_private.member_of(project_id, true)"
        f" OR (assignee_id = {ACTOR} AND rh_private.member_of(project_id, false))",
    ),
    "research_resources": ("id, project_id, title, doi, url, notes, created_by", WORK),
    "mentor_sessions": (
        "id, project_id, advisor_id, scheduled_at, status, feedback",
        f"advisor_id = {ACTOR} AND rh_private.advisor_of(project_id)",
    ),
    "budgets": ("id, project_id, allocated_amount, currency", "rh_private.project_access(project_id, 'finance')"),
    "expenses": (
        "id, budget_id, requester_id, decided_by, category, amount, status, submitted_at, decided_at",
        "rh_private.own_expense(budget_id, requester_id)",
    ),
    "applications": (
        "id, project_id, opportunity_id, submitted_by, submitted_at, status",
        "rh_private.project_access(project_id, 'success') OR rh_private.assigned_evaluator(id)",
    ),
    "application_evaluations": (
        "application_id, evaluator_id, score, feedback, published_at",
        f"evaluator_id = {ACTOR} AND rh_private.has_role('evaluator')",
    ),
}


def upgrade() -> None:
    op.execute("GRANT USAGE ON SCHEMA public TO rh_app, rh_authz")
    op.execute("GRANT USAGE ON SCHEMA rh_private TO rh_authz")
    for table in TABLES:
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY")
    for table, columns in SCOPE_COLUMNS.items():
        op.execute(f"GRANT SELECT ({columns}) ON public.{table} TO rh_authz")
        op.execute(f"CREATE POLICY rh_authz_scope ON public.{table} FOR SELECT TO rh_authz USING (true)")
    for signature, definition in HELPERS:
        op.execute(definition)
        op.execute(f"REVOKE EXECUTE ON FUNCTION rh_private.{signature} FROM PUBLIC")
        op.execute(f"ALTER FUNCTION rh_private.{signature} OWNER TO rh_authz")
        # Policy expressions bind to function OIDs. The application has no
        # private schema USAGE and cannot resolve a direct helper call.
        op.execute(f"GRANT EXECUTE ON FUNCTION rh_private.{signature} TO rh_app")
    for table, (columns, scope) in APP_READ.items():
        op.execute(f"GRANT SELECT ({columns}) ON public.{table} TO rh_app")
        op.execute(f"CREATE POLICY rh_app_read ON public.{table} FOR SELECT TO rh_app USING ({scope})")


def downgrade() -> None:
    for table, (columns, _) in reversed(APP_READ.items()):
        op.execute(f"DROP POLICY rh_app_read ON public.{table}")
        op.execute(f"REVOKE SELECT ({columns}) ON public.{table} FROM rh_app")
    for signature, _ in reversed(HELPERS):
        op.execute(f"DROP FUNCTION rh_private.{signature}")
    for table, columns in reversed(SCOPE_COLUMNS.items()):
        op.execute(f"DROP POLICY rh_authz_scope ON public.{table}")
        op.execute(f"REVOKE SELECT ({columns}) ON public.{table} FROM rh_authz")
    for table in reversed(TABLES):
        op.execute(f"ALTER TABLE public.{table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE public.{table} DISABLE ROW LEVEL SECURITY")
    op.execute("REVOKE USAGE ON SCHEMA rh_private FROM rh_authz")
    op.execute("REVOKE USAGE ON SCHEMA public FROM rh_app, rh_authz")
