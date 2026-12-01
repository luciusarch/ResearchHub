"""Install canonical reporting readers and integrate the email mask."""

from alembic import op

revision = "0014_business_functions"
down_revision = "0013_reporting_views"
branch_labels = None
depends_on = None

FUNCTIONS = (
    (
        "fn_mask_email(text)",
        """
        CREATE FUNCTION public.fn_mask_email(email text)
        RETURNS text LANGUAGE sql IMMUTABLE STRICT SECURITY INVOKER PARALLEL SAFE
        SET search_path = pg_catalog, pg_temp
        RETURN CASE
            WHEN pg_catalog.octet_length($1) > 254 THEN '****'
            WHEN pg_catalog.octet_length(pg_catalog.split_part($1, '@', 1)) <= 64
                 AND $1 COLLATE pg_catalog.pg_unicode_fast ~ (
                     '^[[:alnum:]_+%-]+([.][[:alnum:]_+%-]+)*@' ||
                     '[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?' ||
                     '([.][A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$'
                 )
            THEN pg_catalog.left($1, 1) || '***'
            ELSE '****'
        END
        """,
    ),
    (
        "fn_calculate_project_progress(bigint)",
        """
        CREATE FUNCTION public.fn_calculate_project_progress(project_id bigint)
        RETURNS numeric LANGUAGE sql STABLE STRICT SECURITY INVOKER PARALLEL RESTRICTED
        SET search_path = pg_catalog, pg_temp
        RETURN (
            SELECT p.progress_pct
            FROM public.v_project_progress AS p
            WHERE p.project_id = $1
              AND NOT pg_catalog.row_security_active('public.tasks'::pg_catalog.regclass)
        )
        """,
    ),
    (
        "fn_get_remaining_budget(bigint)",
        """
        CREATE FUNCTION public.fn_get_remaining_budget(project_id bigint)
        RETURNS numeric LANGUAGE sql STABLE STRICT SECURITY INVOKER PARALLEL RESTRICTED
        SET search_path = pg_catalog, pg_temp
        RETURN (
            SELECT b.remaining_amount
            FROM public.v_project_budget_summary AS b
            WHERE b.project_id = $1
        )
        """,
    ),
    (
        "fn_calculate_project_eval_score(bigint)",
        """
        CREATE FUNCTION public.fn_calculate_project_eval_score(project_id bigint)
        RETURNS numeric LANGUAGE sql STABLE STRICT SECURITY INVOKER PARALLEL RESTRICTED
        SET search_path = pg_catalog, pg_temp
        RETURN (
            SELECT s.published_avg_score
            FROM public.v_project_success_stats AS s
            WHERE s.project_id = $1
              AND NOT pg_catalog.row_security_active('public.applications'::pg_catalog.regclass)
              AND NOT pg_catalog.row_security_active('public.application_evaluations'::pg_catalog.regclass)
        )
        """,
    ),
)

MASK_VIEW = """
    CREATE OR REPLACE VIEW public.v_masked_student_profiles
    WITH (security_invoker = true, security_barrier = true) AS
    SELECT u.id AS user_id, u.display_name,
           {email} AS masked_email,
           CASE WHEN u.phone IS NOT NULL THEN '***'::text END AS masked_phone
    FROM public.users AS u
    WHERE u.is_active AND EXISTS (
        SELECT 1
        FROM public.user_roles AS ur
        JOIN public.roles AS r ON r.id = ur.role_id
        WHERE ur.user_id = u.id AND r.code = 'student'
    )
"""


def upgrade() -> None:
    for signature, definition in FUNCTIONS:
        op.execute(definition)
        op.execute(f"REVOKE EXECUTE ON FUNCTION public.{signature} FROM PUBLIC")

    op.execute(MASK_VIEW.format(email="public.fn_mask_email(u.email)"))
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.v_masked_student_profiles FROM PUBLIC")


def downgrade() -> None:
    placeholder = "CASE WHEN u.email IS NOT NULL THEN '***'::text END"
    op.execute(MASK_VIEW.format(email=placeholder))
    for signature, _ in reversed(FUNCTIONS):
        op.execute(f"DROP FUNCTION public.{signature}")
