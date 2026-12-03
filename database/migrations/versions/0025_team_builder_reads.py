"""Provide narrow actor-scoped reads for the Team Builder product surface."""

from alembic import op

revision = "0025_team_builder_reads"
down_revision = "0024_recommendation_scoring"
branch_labels = None
depends_on = None

ROUTINES = (
    "rh_team.get_recommendation_profile()",
    "rh_team.can_discover_recommendations(bigint)",
    "rh_team.recommendation_candidate_name(bigint,bigint)",
)


def upgrade():
    op.execute("GRANT SELECT (display_name) ON public.users TO rh_recommend")
    op.execute("""
        CREATE FUNCTION rh_team.get_recommendation_profile()
        RETURNS TABLE (
            current_consent_version integer, consent_version integer, consent_granted_at timestamptz,
            consent_withdrawn_at timestamptz, participating boolean, availability_hours numeric,
            interest_category text, experience_count integer
        )
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        AS $profile$
            SELECT 1, p.consent_version, p.consent_granted_at, p.consent_withdrawn_at,
                   (p.consent_version = 1 AND p.consent_granted_at IS NOT NULL AND p.consent_withdrawn_at IS NULL),
                   p.availability_hours, p.interest_category, p.experience_count
            FROM (SELECT rh_private.actor_id() AS id) AS actor
            LEFT JOIN public.recommendation_profiles AS p ON p.user_id = actor.id
            WHERE actor.id IS NOT NULL AND rh_private.has_role('student')
        $profile$;

        CREATE FUNCTION rh_team.can_discover_recommendations(project_id bigint) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        RETURN EXISTS (SELECT FROM rh_private.recommendation_context(project_id));

        CREATE FUNCTION rh_team.recommendation_candidate_name(project_id bigint, candidate_id bigint) RETURNS text
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        RETURN (
            SELECT u.display_name
            FROM rh_private.eligible_recommendation_ids(project_id, candidate_id) AS e
            JOIN public.users AS u ON u.id = e.user_id
        );
    """)
    for signature in ROUTINES:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"ALTER FUNCTION {signature} OWNER TO rh_recommend")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO rh_app")


def downgrade():
    for signature in reversed(ROUTINES):
        op.execute(f"DROP FUNCTION {signature}")
    op.execute("REVOKE SELECT (display_name) ON public.users FROM rh_recommend")
