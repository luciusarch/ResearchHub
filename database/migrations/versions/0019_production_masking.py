"""Serve canonical contact masks through RLS-bound owner-context projection."""

from pathlib import Path
from runpy import run_path

from alembic import op

revision = "0019_production_masking"
down_revision = "0018_authorized_reports"
branch_labels = None
depends_on = None

PHONE_MASK = """
CREATE FUNCTION public.fn_mask_phone(phone text)
RETURNS text LANGUAGE sql IMMUTABLE STRICT SECURITY INVOKER PARALLEL SAFE
SET search_path = pg_catalog, pg_temp
RETURN CASE
    WHEN octet_length(phone) BETWEEN 7 AND 30 THEN
        CASE
            WHEN phone COLLATE pg_catalog."C" ~ '^[+]?[0-9]+([ .-][0-9]+)*$'
                 AND length(translate(phone, '+ .-', '')) BETWEEN 7 AND 15
            THEN '****' || right(translate(phone, '+ .-', ''), 2)
            ELSE '****'
        END
    ELSE '****'
END
"""

SCOPE = """
CREATE FUNCTION rh_private.can_mask_student(subject_id bigint)
RETURNS boolean LANGUAGE sql STABLE STRICT SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
SET row_security = on
RETURN EXISTS (
    SELECT FROM public.user_roles AS ur JOIN public.roles AS r ON r.id = ur.role_id
    WHERE ur.user_id = subject_id AND r.code = 'student'
)
AND (
    subject_id = rh_private.actor_id()
    OR EXISTS (
        SELECT FROM public.project_members AS m JOIN public.projects AS p ON p.id = m.project_id
        WHERE m.user_id = subject_id AND m.ended_at IS NULL AND p.status = 'active'
          AND rh_private.project_access(p.id, 'work')
    )
)
"""


def upgrade() -> None:
    op.execute(PHONE_MASK)
    op.execute("ALTER FUNCTION public.fn_mask_phone(text) OWNER TO rh_owner")
    op.execute("REVOKE EXECUTE ON FUNCTION public.fn_mask_phone(text) FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA public TO rh_mask")
    op.execute("GRANT SELECT (status) ON public.projects TO rh_authz")
    op.execute(SCOPE)
    op.execute("ALTER FUNCTION rh_private.can_mask_student(bigint) OWNER TO rh_authz")
    op.execute("REVOKE EXECUTE ON FUNCTION rh_private.can_mask_student(bigint) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION rh_private.can_mask_student(bigint) TO rh_mask, rh_app")
    op.execute("GRANT SELECT (id, display_name, is_active, email, phone) ON public.users TO rh_mask")
    op.execute("""
        CREATE POLICY rh_mask_read ON public.users FOR SELECT TO rh_mask
        USING (is_active AND rh_private.can_mask_student(id))
    """)
    # PostgreSQL checks EXECUTE on view expressions as the invoker. These
    # pure functions cannot read any relation or reveal the unmasked input.
    op.execute("""
        GRANT EXECUTE ON FUNCTION public.fn_mask_email(text), public.fn_mask_phone(text)
        TO rh_mask, rh_app
    """)
    op.execute("""
        CREATE OR REPLACE VIEW public.v_masked_student_profiles
        WITH (security_invoker = false, security_barrier = true) AS
        SELECT u.id AS user_id, u.display_name,
               public.fn_mask_email(u.email) AS masked_email,
               public.fn_mask_phone(u.phone) AS masked_phone
        FROM public.users AS u
    """)
    op.execute("ALTER VIEW public.v_masked_student_profiles OWNER TO rh_mask")
    op.execute("REVOKE ALL ON public.v_masked_student_profiles FROM PUBLIC")
    op.execute("GRANT SELECT ON public.v_masked_student_profiles TO rh_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON public.v_masked_student_profiles FROM rh_app")
    op.execute("ALTER VIEW public.v_masked_student_profiles OWNER TO rh_owner")
    old_view = run_path(str(Path(__file__).with_name("0014_business_functions.py")))["MASK_VIEW"]
    op.execute(old_view.format(email="public.fn_mask_email(u.email)"))
    op.execute("REVOKE EXECUTE ON FUNCTION public.fn_mask_email(text) FROM rh_mask, rh_app")
    op.execute("DROP FUNCTION public.fn_mask_phone(text)")
    op.execute("DROP POLICY rh_mask_read ON public.users")
    op.execute("REVOKE SELECT (id, display_name, is_active, email, phone) ON public.users FROM rh_mask")
    op.execute("DROP FUNCTION rh_private.can_mask_student(bigint)")
    op.execute("REVOKE SELECT (status) ON public.projects FROM rh_authz")
    op.execute("REVOKE USAGE ON SCHEMA public FROM rh_mask")
