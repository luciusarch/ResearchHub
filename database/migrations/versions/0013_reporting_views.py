"""Install native reporting views without changing domain tables."""

from alembic import op

revision = "0013_reporting_views"
down_revision = "0012_business_procedures"
branch_labels = None
depends_on = None

ACTIVE_STUDENT = """
    u.is_active AND EXISTS (
        SELECT 1
        FROM public.user_roles AS ur
        JOIN public.roles AS r ON r.id = ur.role_id
        WHERE ur.user_id = u.id AND r.code = 'student'
    )
"""

MASKED_PROFILES = "v_masked_student_profiles"
VIEWS = {
    "v_project_progress": """
        WITH task_totals AS (
            SELECT t.project_id, count(*) AS eligible_count,
                   count(*) FILTER (WHERE t.status = 'done') AS done_count
            FROM public.tasks AS t
            WHERE t.status IN ('todo', 'in_progress', 'review', 'done')
            GROUP BY t.project_id
        )
        SELECT p.id AS project_id,
               COALESCE(t.eligible_count, 0) AS eligible_count,
               COALESCE(t.done_count, 0) AS done_count,
               COALESCE(100.00 * t.done_count / NULLIF(t.eligible_count, 0), 0)::numeric(5,2) AS progress_pct
        FROM public.projects AS p
        LEFT JOIN task_totals AS t ON t.project_id = p.id
    """,
    "v_student_skills": f"""
        SELECT u.id AS user_id, s.id AS skill_id, s.label AS skill_label, us.proficiency
        FROM public.users AS u
        LEFT JOIN (public.user_skills AS us JOIN public.skills AS s ON s.id = us.skill_id)
          ON us.user_id = u.id
        WHERE {ACTIVE_STUDENT}
    """,
    "v_team_workload": """
        WITH task_totals AS (
            SELECT t.project_id, t.assignee_id,
                   count(*) FILTER (WHERE t.status IN ('todo', 'in_progress', 'review')) AS open_count,
                   count(*) FILTER (WHERE t.status = 'done') AS done_count
            FROM public.tasks AS t
            WHERE t.assignee_id IS NOT NULL AND t.status IN ('todo', 'in_progress', 'review', 'done')
            GROUP BY t.project_id, t.assignee_id
        )
        SELECT m.project_id, m.user_id,
               COALESCE(t.open_count, 0) AS open_count, COALESCE(t.done_count, 0) AS done_count
        FROM public.project_members AS m
        LEFT JOIN task_totals AS t ON t.project_id = m.project_id AND t.assignee_id = m.user_id
        WHERE m.ended_at IS NULL
    """,
    "v_active_opportunities": """
        SELECT o.id AS opportunity_id, o.title, o.organizer, o.category, o.closes_at, o.max_team_size
        FROM public.opportunities AS o
        WHERE o.status = 'open'
          AND o.opens_at <= pg_catalog.statement_timestamp()
          AND pg_catalog.statement_timestamp() < o.closes_at
    """,
    "v_mentor_workload": """
        WITH active_assignments AS (
            SELECT a.project_id, a.advisor_id
            FROM public.project_advisors AS a
            WHERE a.ended_at IS NULL
        ),
        assignments AS (
            SELECT a.advisor_id, count(*) AS active_project_count
            FROM active_assignments AS a
            GROUP BY a.advisor_id
        ),
        sessions AS (
            SELECT s.advisor_id, count(*) AS upcoming_session_count
            FROM public.mentor_sessions AS s
            JOIN active_assignments AS a ON a.project_id = s.project_id AND a.advisor_id = s.advisor_id
            WHERE s.status = 'scheduled' AND s.scheduled_at > pg_catalog.statement_timestamp()
            GROUP BY s.advisor_id
        )
        SELECT a.advisor_id, a.active_project_count, COALESCE(s.upcoming_session_count, 0) AS upcoming_session_count
        FROM assignments AS a
        LEFT JOIN sessions AS s ON s.advisor_id = a.advisor_id
    """,
    "v_project_budget_summary": """
        WITH expense_totals AS (
            SELECT e.budget_id,
                   sum(e.amount) FILTER (WHERE e.status = 'approved') AS approved_amount,
                   sum(e.amount) FILTER (WHERE e.status = 'pending') AS pending_amount
            FROM public.expenses AS e
            WHERE e.status IN ('approved', 'pending')
            GROUP BY e.budget_id
        )
        SELECT b.project_id, b.currency, b.allocated_amount,
               COALESCE(e.approved_amount, 0.00)::numeric(14,2) AS approved_amount,
               COALESCE(e.pending_amount, 0.00) AS pending_amount,
               (b.allocated_amount - COALESCE(e.approved_amount, 0.00))::numeric(14,2) AS remaining_amount,
               COALESCE(100.00 * e.approved_amount / NULLIF(b.allocated_amount, 0), 0)::numeric(5,2) AS utilization_pct
        FROM public.budgets AS b
        LEFT JOIN expense_totals AS e ON e.budget_id = b.id
        -- RH-009 must prove complete expense visibility before exposing balances under RLS.
        WHERE NOT pg_catalog.row_security_active('public.expenses'::pg_catalog.regclass)
    """,
    "v_project_success_stats": """
        WITH published_scores AS (
            SELECT e.application_id, avg(e.score) AS application_score
            FROM public.application_evaluations AS e
            WHERE e.published_at IS NOT NULL
            GROUP BY e.application_id
        ),
        application_totals AS (
            SELECT a.project_id, count(*) AS application_count,
                   count(*) FILTER (WHERE a.status = 'accepted') AS accepted_count,
                   avg(s.application_score)::numeric(5,2) AS published_avg_score
            FROM public.applications AS a
            LEFT JOIN published_scores AS s ON s.application_id = a.id
            GROUP BY a.project_id
        )
        SELECT p.id AS project_id, COALESCE(a.application_count, 0) AS application_count,
               COALESCE(a.accepted_count, 0) AS accepted_count, a.published_avg_score
        FROM public.projects AS p
        LEFT JOIN application_totals AS a ON a.project_id = p.id
    """,
    MASKED_PROFILES: f"""
        SELECT u.id AS user_id, u.display_name,
               CASE WHEN u.email IS NOT NULL THEN '***'::text END AS masked_email,
               CASE WHEN u.phone IS NOT NULL THEN '***'::text END AS masked_phone
        FROM public.users AS u
        WHERE {ACTIVE_STUDENT}
    """,
}


def upgrade() -> None:
    for name, query in VIEWS.items():
        options = "security_invoker = true"
        if name == MASKED_PROFILES:
            options += ", security_barrier = true"
        op.execute(f"CREATE VIEW public.{name} WITH ({options}) AS {query}")
        op.execute(f"REVOKE ALL PRIVILEGES ON TABLE public.{name} FROM PUBLIC")


def downgrade() -> None:
    for name in reversed(VIEWS):
        op.execute(f"DROP VIEW public.{name}")
