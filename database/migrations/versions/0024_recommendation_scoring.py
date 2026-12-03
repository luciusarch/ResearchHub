"""Add canonical ADR-007 compatibility and deterministic ranking functions."""

from alembic import op

revision = "0024_recommendation_scoring"
down_revision = "0023_recommendation_consent"
branch_labels = None
depends_on = None

ACTIVE_PROJECT = "rh_private.recommendation_project_active(bigint)"
SCORE_GATEWAY = "rh_team.calculate_recommendation_compatibility(bigint,bigint)"
SCORE_FUNCTION = "public.fn_calculate_team_compatibility(bigint,bigint)"
RANK_GATEWAY = "rh_team.rank_recommendation_candidates(bigint,integer)"
RANK_FUNCTION = "public.fn_recommend_team_members(bigint,integer)"
SCORE_COLUMNS = """
    coverage_score numeric(5,2), availability_score numeric(5,2), interest_score numeric(5,2),
    experience_score numeric(5,2), total_score numeric(5,2), total_gap numeric,
    covered_slots bigint, matched_skills jsonb
"""
RANK_COLUMNS = "user_id bigint, total_score numeric(5,2), explanation jsonb"

SCORE = """
    WITH candidate AS MATERIALIZED (
        SELECT e.user_id, context.linked_category
        FROM rh_private.eligible_recommendation_ids($1, $2) AS e
        CROSS JOIN rh_private.recommendation_context($1) AS context
        WHERE $2 IS NOT NULL
    )
    SELECT
        (div(points.coverage * 100 + points.denominator * 0.5, points.denominator) * 0.01)::numeric(5,2),
        points.availability::numeric(5,2),
        points.interest::numeric(5,2),
        points.experience::numeric(5,2),
        (div((points.coverage + points.denominator * (points.availability + points.interest + points.experience))
              * 100 + points.denominator * 0.5, points.denominator) * 0.01)::numeric(5,2),
        coverage.total_gap, coverage.covered_slots, coverage.matched_skills
    FROM candidate AS c
    JOIN public.recommendation_profiles AS p ON p.user_id = c.user_id
    CROSS JOIN LATERAL (
        SELECT coalesce(sum(gaps.remaining), 0) AS total_gap,
               count(cs.user_id) FILTER (WHERE gaps.remaining > 0) AS covered_slots,
               coalesce(jsonb_agg(jsonb_build_object(
                   'skill_id', ps.skill_id::text, 'skill_label', s.label, 'gap', gaps.remaining
               ) ORDER BY ps.skill_id) FILTER (WHERE gaps.remaining > 0 AND cs.user_id IS NOT NULL),
               '[]'::jsonb) AS matched_skills
        FROM public.project_skills AS ps
        JOIN public.skills AS s ON s.id = ps.skill_id
        CROSS JOIN LATERAL (
            SELECT greatest(ps.required_count - count(*), 0) AS remaining
            FROM public.project_members AS m
            JOIN public.user_skills AS ms ON ms.user_id = m.user_id AND ms.skill_id = ps.skill_id
                 AND ms.proficiency >= ps.required_level
            WHERE m.project_id = ps.project_id AND m.ended_at IS NULL
        ) AS gaps
        LEFT JOIN public.user_skills AS cs ON cs.user_id = c.user_id AND cs.skill_id = ps.skill_id
             AND cs.proficiency >= ps.required_level
        WHERE ps.project_id = $1
    ) AS coverage
    CROSS JOIN LATERAL (
        -- Keep the ratio as a fraction until exact rounding to cents.
        SELECT greatest(coverage.total_gap, 1) AS denominator,
               55::numeric * coverage.covered_slots AS coverage,
               2 * least(coalesce(p.availability_hours, 0), 10) AS availability,
               CASE WHEN p.interest_category COLLATE pg_catalog."C" = c.linked_category COLLATE pg_catalog."C"
                    THEN 15 ELSE 0 END AS interest,
               2 * least(coalesce(p.experience_count, 0), 5) AS experience
    ) AS points
"""

RANK = """
BEGIN
    IF max_results IS NULL OR max_results NOT BETWEEN 1 AND 50 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'max_results must be between 1 and 50';
    END IF;

    RETURN QUERY
    SELECT e.user_id, s.total_score,
           jsonb_build_object('coverage_score', s.coverage_score, 'availability_score', s.availability_score,
                              'interest_score', s.interest_score, 'experience_score', s.experience_score,
                              'total_gap', s.total_gap, 'covered_slots', s.covered_slots,
                              'matched_skills', s.matched_skills)
    FROM rh_private.eligible_recommendation_ids(project_id, NULL) AS e
    CROSS JOIN LATERAL public.fn_calculate_team_compatibility(project_id, e.user_id) AS s
    ORDER BY s.total_score DESC, e.user_id ASC
    LIMIT max_results;
END
"""


def upgrade():
    op.execute("""
        CREATE FUNCTION rh_private.recommendation_project_active(candidate_project bigint) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        RETURN rh_private.has_role('student') AND EXISTS (
            SELECT FROM public.projects AS p WHERE p.id = candidate_project AND p.status = 'active'
        );
    """)
    op.execute(f"REVOKE ALL ON FUNCTION {ACTIVE_PROJECT} FROM PUBLIC")
    op.execute(f"ALTER FUNCTION {ACTIVE_PROJECT} OWNER TO rh_authz")
    op.execute(f"GRANT EXECUTE ON FUNCTION {ACTIVE_PROJECT} TO rh_recommend")
    op.execute("""
        ALTER POLICY rh019_read ON public.project_members
        USING (ended_at IS NULL AND rh_private.recommendation_project_active(project_id));
    """)
    op.execute(f"""
        CREATE FUNCTION rh_team.calculate_recommendation_compatibility(project_id bigint, candidate_id bigint)
        RETURNS TABLE ({SCORE_COLUMNS})
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        AS $score${SCORE}$score$;

        CREATE FUNCTION public.fn_calculate_team_compatibility(project_id bigint, candidate_id bigint)
        RETURNS TABLE ({SCORE_COLUMNS})
        LANGUAGE sql STABLE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        AS $score$
            SELECT s.coverage_score, s.availability_score, s.interest_score, s.experience_score,
                   s.total_score, s.total_gap, s.covered_slots, s.matched_skills
            FROM rh_team.calculate_recommendation_compatibility($1, $2) AS s
        $score$;

        CREATE FUNCTION rh_team.rank_recommendation_candidates(project_id bigint, max_results integer)
        RETURNS TABLE ({RANK_COLUMNS})
        LANGUAGE plpgsql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        AS $rank${RANK}$rank$;

        CREATE FUNCTION public.fn_recommend_team_members(project_id bigint, max_results integer)
        RETURNS TABLE ({RANK_COLUMNS})
        LANGUAGE sql STABLE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        AS $rank$
            SELECT r.user_id, r.total_score, r.explanation
            FROM rh_team.rank_recommendation_candidates($1, $2) AS r
            ORDER BY r.total_score DESC, r.user_id ASC
        $rank$;
    """)
    for signature in (SCORE_GATEWAY, RANK_GATEWAY):
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"ALTER FUNCTION {signature} OWNER TO rh_recommend")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO rh_app")
    for signature in (SCORE_FUNCTION, RANK_FUNCTION):
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"ALTER FUNCTION {signature} OWNER TO rh_owner")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO rh_app, rh_recommend")


def downgrade():
    for signature in (RANK_FUNCTION, RANK_GATEWAY, SCORE_FUNCTION, SCORE_GATEWAY):
        op.execute(f"DROP FUNCTION {signature}")

    op.execute("ALTER POLICY rh019_read ON public.project_members USING (ended_at IS NULL)")
    op.execute(f"DROP FUNCTION {ACTIVE_PROJECT}")
