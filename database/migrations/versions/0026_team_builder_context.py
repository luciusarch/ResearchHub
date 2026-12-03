"""Expose project capacity and skill gaps to eligible recommendation leaders."""

from alembic import op

revision = "0026_team_builder_context"
down_revision = "0025_team_builder_reads"
branch_labels = None
depends_on = None

SIGNATURE = "rh_team.recommendation_project_context(bigint)"


def upgrade():
    op.execute("""
        CREATE FUNCTION rh_team.recommendation_project_context(target_project bigint)
        RETURNS TABLE (capacity integer, active_members integer, remaining_capacity integer,
                       total_gap numeric, required_skills jsonb)
        LANGUAGE sql STABLE STRICT SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp SET row_security = on
        AS $context$
            WITH authorized AS MATERIALIZED (
                SELECT FROM rh_private.recommendation_context(target_project)
            ),
            members AS MATERIALIZED (
                SELECT m.user_id FROM authorized
                CROSS JOIN public.project_members AS m
                WHERE m.project_id = target_project AND m.ended_at IS NULL
            )
            SELECT size.capacity, size.active_members, size.capacity - size.active_members,
                   COALESCE(gaps.total, 0), COALESCE(gaps.items, '[]'::jsonb)
            FROM authorized
            JOIN public.projects AS p ON p.id = target_project
            LEFT JOIN public.opportunities AS o ON o.id = p.opportunity_id
            CROSS JOIN LATERAL (
                SELECT COALESCE(o.max_team_size, p.independent_team_limit) AS capacity,
                       (SELECT count(*)::integer FROM members) AS active_members
            ) AS size
            CROSS JOIN LATERAL (
                SELECT sum(greatest(ps.required_count - qualified.members, 0)) AS total,
                       jsonb_agg(jsonb_build_object(
                           'skill_id', ps.skill_id::text, 'skill_label', s.label,
                           'required_proficiency', ps.required_level, 'required_members', ps.required_count,
                           'qualified_active_members', qualified.members,
                           'gap', greatest(ps.required_count - qualified.members, 0)
                       ) ORDER BY ps.skill_id) AS items
                FROM public.project_skills AS ps
                JOIN public.skills AS s ON s.id = ps.skill_id
                CROSS JOIN LATERAL (
                    SELECT count(*) AS members
                    FROM members
                    JOIN public.user_skills AS ms ON ms.user_id = members.user_id
                    WHERE ms.skill_id = ps.skill_id AND ms.proficiency >= ps.required_level
                ) AS qualified
                WHERE ps.project_id = p.id
            ) AS gaps;
        $context$;
    """)
    op.execute(f"REVOKE ALL ON FUNCTION {SIGNATURE} FROM PUBLIC")
    op.execute(f"ALTER FUNCTION {SIGNATURE} OWNER TO rh_recommend")
    op.execute(f"GRANT EXECUTE ON FUNCTION {SIGNATURE} TO rh_app")


def downgrade():
    op.execute(f"DROP FUNCTION {SIGNATURE}")
