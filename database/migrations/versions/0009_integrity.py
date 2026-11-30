"""Guard project leadership, membership, and authoritative team capacity."""

import sqlalchemy as sa
from alembic import op

revision = "0009_integrity"
down_revision = "0008_currency_codes"
branch_labels = None
depends_on = None

SHARED_FUNCTIONS = """
CREATE FUNCTION public.rh004_require_read_committed() RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION USING
            ERRCODE = '0A000', CONSTRAINT = 'rh004_write_isolation',
            MESSAGE = 'Integrity-guarded writes require READ COMMITTED';
    END IF;
END;
$body$;

CREATE FUNCTION public.rh004_reject_truncate() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
BEGIN
    RAISE EXCEPTION USING
        ERRCODE = 'P2001', CONSTRAINT = 'rh004_truncate',
        MESSAGE = 'Truncation is blocked on integrity-guarded tables';
END;
$body$;
"""

TEAM_FUNCTIONS = """
CREATE FUNCTION public.rh004_lock_team(target_project bigint) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
DECLARE
    linked_opportunity bigint;
BEGIN
    PERFORM public.rh004_require_read_committed();

    -- The project ID and its opportunity link are immutable, so this
    -- discovery read can precede acquisition of both serialization locks.
    SELECT opportunity_id INTO linked_opportunity
      FROM public.projects
     WHERE id = target_project;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = '23503', CONSTRAINT = 'rh004_team_project_exists',
            MESSAGE = 'Project does not exist';
    END IF;

    IF linked_opportunity IS NOT NULL THEN
        PERFORM 1 FROM public.opportunities
         WHERE id = linked_opportunity FOR NO KEY UPDATE;
    END IF;
    PERFORM 1 FROM public.projects
     WHERE id = target_project FOR NO KEY UPDATE;
END;
$body$;

CREATE FUNCTION public.rh004_assert_team_capacity(target_project bigint) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
DECLARE
    team_limit integer;
    active_count bigint;
BEGIN
    -- Callers have already acquired the relevant parent locks. In READ
    -- COMMITTED each SQL command in this VOLATILE function can see commits
    -- that became visible while lock acquisition was waiting.
    SELECT COALESCE(o.max_team_size, p.independent_team_limit) INTO team_limit
      FROM public.projects AS p
      LEFT JOIN public.opportunities AS o ON o.id = p.opportunity_id
     WHERE p.id = target_project;

    SELECT count(*) INTO active_count
      FROM public.project_members
     WHERE project_id = target_project AND ended_at IS NULL;
    IF active_count > team_limit THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_team_capacity',
            MESSAGE = 'Active team exceeds its capacity';
    END IF;
END;
$body$;

CREATE FUNCTION public.rh004_assert_active_leader(target_project bigint) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
BEGIN
    IF EXISTS (
        SELECT 1 FROM public.projects AS p
         WHERE p.id = target_project AND p.status <> 'archived'
           AND NOT EXISTS (
                SELECT 1 FROM public.project_members AS m
                 WHERE m.project_id = p.id
                   AND m.ended_at IS NULL AND m.member_role = 'leader'
           )
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_active_leader',
            MESSAGE = 'Project requires an active leader';
    END IF;
END;
$body$;
"""

OPPORTUNITY_TRIGGER = """
CREATE FUNCTION public.rh004_guard_opportunity() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
DECLARE
    linked_project bigint;
    active_count bigint;
BEGIN
    PERFORM public.rh004_require_read_committed();
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_opportunity_delete',
            MESSAGE = 'Physical opportunity deletion is blocked';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status = 'closed' THEN
            RAISE EXCEPTION USING
                ERRCODE = 'P2001', CONSTRAINT = 'rh004_opportunity_status',
                MESSAGE = 'New opportunity must be draft or open';
        END IF;
        RETURN NEW;
    END IF;

    IF NEW.id IS DISTINCT FROM OLD.id THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_opportunity_identity',
            MESSAGE = 'Opportunity identity cannot change';
    END IF;
    IF NEW.status IN ('draft', 'open', 'closed') AND NEW.status <> OLD.status
       AND NOT (
           (OLD.status = 'draft' AND NEW.status = 'open')
           OR (OLD.status = 'open' AND NEW.status = 'closed')
       ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_opportunity_status',
            MESSAGE = 'Opportunity transition is not allowed';
    END IF;

    IF NEW.max_team_size < OLD.max_team_size THEN
        -- The UPDATE has already locked the opportunity row. New linked
        -- projects and membership changes take that lock before proceeding.
        FOR linked_project IN
            SELECT id FROM public.projects
             WHERE opportunity_id = OLD.id ORDER BY id FOR NO KEY UPDATE
        LOOP
            SELECT count(*) INTO active_count FROM public.project_members
             WHERE project_id = linked_project AND ended_at IS NULL;
            IF active_count > NEW.max_team_size THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P2001', CONSTRAINT = 'rh004_team_capacity',
                    MESSAGE = 'Opportunity limit is below an active team size';
            END IF;
        END LOOP;
    END IF;
    RETURN NEW;
END;
$body$;

CREATE TRIGGER rh004_guard_opportunity
BEFORE INSERT OR UPDATE OR DELETE ON public.opportunities
FOR EACH ROW EXECUTE FUNCTION public.rh004_guard_opportunity();

CREATE TRIGGER rh004_block_truncate
BEFORE TRUNCATE ON public.opportunities
FOR EACH STATEMENT EXECUTE FUNCTION public.rh004_reject_truncate();
"""

PROJECT_TRIGGER = """
CREATE FUNCTION public.rh004_guard_project() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
DECLARE
    active_count bigint;
BEGIN
    PERFORM public.rh004_require_read_committed();
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_project_delete',
            MESSAGE = 'Physical project deletion is blocked';
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.status IN ('completed', 'archived') THEN
            RAISE EXCEPTION USING
                ERRCODE = 'P2001', CONSTRAINT = 'rh004_project_status',
                MESSAGE = 'New project must be planning or active';
        END IF;
        IF NEW.opportunity_id IS NOT NULL THEN
            PERFORM 1 FROM public.opportunities
             WHERE id = NEW.opportunity_id FOR NO KEY UPDATE;
            IF NOT FOUND THEN
                RAISE EXCEPTION USING
                    ERRCODE = '23503', CONSTRAINT = 'fk_projects_opportunity_id_opportunities',
                    MESSAGE = 'Opportunity does not exist';
            END IF;
        END IF;
        RETURN NEW;
    END IF;

    IF NEW.id IS DISTINCT FROM OLD.id OR NEW.opportunity_id IS DISTINCT FROM OLD.opportunity_id THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_project_identity',
            MESSAGE = 'Project identity and opportunity link cannot change';
    END IF;
    IF NEW.status IN ('planning', 'active', 'completed', 'archived') AND NEW.status <> OLD.status
       AND NOT (
           (OLD.status = 'planning' AND NEW.status IN ('active', 'archived'))
           OR (OLD.status = 'active' AND NEW.status IN ('completed', 'archived'))
           OR (OLD.status = 'completed' AND NEW.status = 'archived')
       ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_project_status',
            MESSAGE = 'Project transition is not allowed';
    END IF;

    -- The project row is already locked. Dependent inserts and updates
    -- also serialize on that row before performing their own checks.
    IF NEW.starts_at IS DISTINCT FROM OLD.starts_at AND (
        EXISTS (SELECT 1 FROM public.tasks WHERE project_id = OLD.id)
        OR EXISTS (SELECT 1 FROM public.milestones WHERE project_id = OLD.id)
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_project_start',
            MESSAGE = 'Project start cannot change while tasks or milestones exist';
    END IF;

    IF NEW.independent_team_limit < OLD.independent_team_limit THEN
        SELECT count(*) INTO active_count FROM public.project_members
         WHERE project_id = OLD.id AND ended_at IS NULL;
        IF active_count > NEW.independent_team_limit THEN
            RAISE EXCEPTION USING
                ERRCODE = 'P2001', CONSTRAINT = 'rh004_team_capacity',
                MESSAGE = 'Project limit is below the active team size';
        END IF;
    END IF;
    RETURN NEW;
END;
$body$;

CREATE TRIGGER rh004_guard_project
BEFORE INSERT OR UPDATE OR DELETE ON public.projects
FOR EACH ROW EXECUTE FUNCTION public.rh004_guard_project();

CREATE TRIGGER rh004_block_truncate
BEFORE TRUNCATE ON public.projects
FOR EACH STATEMENT EXECUTE FUNCTION public.rh004_reject_truncate();
"""

MEMBERSHIP_TRIGGERS = """
CREATE FUNCTION public.rh004_lock_membership_write() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
BEGIN
    IF TG_OP = 'DELETE' THEN
        PERFORM public.rh004_lock_team(OLD.project_id);
        RETURN OLD;
    END IF;

    IF TG_OP = 'UPDATE' AND (
        NEW.project_id IS DISTINCT FROM OLD.project_id OR NEW.user_id IS DISTINCT FROM OLD.user_id
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_member_identity',
            MESSAGE = 'Membership identity cannot change';
    END IF;

    IF NEW.project_id IS NULL THEN
        RETURN NEW;
    END IF;
    PERFORM public.rh004_lock_team(NEW.project_id);
    RETURN NEW;
END;
$body$;

CREATE FUNCTION public.rh004_check_membership_capacity() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
BEGIN
    PERFORM public.rh004_assert_team_capacity(NEW.project_id);
    RETURN NULL;
END;
$body$;

CREATE FUNCTION public.rh004_check_required_leader() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog
SET row_security = off
AS $body$
BEGIN
    IF TG_TABLE_NAME = 'projects' THEN
        PERFORM public.rh004_assert_active_leader(NEW.id);
    ELSIF TG_OP = 'DELETE' THEN
        PERFORM public.rh004_assert_active_leader(OLD.project_id);
    ELSE
        PERFORM public.rh004_assert_active_leader(NEW.project_id);
    END IF;
    RETURN NULL;
END;
$body$;

CREATE TRIGGER rh004_lock_membership_write
BEFORE INSERT OR UPDATE OR DELETE ON public.project_members
FOR EACH ROW EXECUTE FUNCTION public.rh004_lock_membership_write();

CREATE TRIGGER rh004_check_membership_capacity
AFTER INSERT OR UPDATE ON public.project_members
FOR EACH ROW WHEN (NEW.ended_at IS NULL)
EXECUTE FUNCTION public.rh004_check_membership_capacity();

CREATE CONSTRAINT TRIGGER rh004_project_required_leader
AFTER INSERT OR UPDATE ON public.projects
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION public.rh004_check_required_leader();

CREATE CONSTRAINT TRIGGER rh004_member_required_leader
AFTER INSERT OR UPDATE OR DELETE ON public.project_members
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION public.rh004_check_required_leader();

CREATE TRIGGER rh004_block_truncate
BEFORE TRUNCATE ON public.project_members
FOR EACH STATEMENT EXECUTE FUNCTION public.rh004_reject_truncate();
"""

PREFLIGHT = """
LOCK TABLE public.opportunities, public.projects, public.project_members
IN SHARE ROW EXCLUSIVE MODE;

DO $body$
BEGIN
    IF EXISTS (
        SELECT 1 FROM public.project_members
         WHERE ended_at IS NULL AND member_role = 'leader'
         GROUP BY project_id HAVING count(*) > 1
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = '23505', CONSTRAINT = 'ux_project_members_active_leader',
            MESSAGE = 'Existing project has multiple active leaders',
            HINT = 'Resolve project leadership before applying RH-004';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.projects AS p WHERE p.status <> 'archived'
          AND NOT EXISTS (
            SELECT 1 FROM public.project_members AS m
             WHERE m.project_id = p.id AND m.ended_at IS NULL AND m.member_role = 'leader'
          )
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_active_leader',
            MESSAGE = 'Existing project has no required active leader',
            HINT = 'Resolve project leadership before applying RH-004';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.projects AS p
        LEFT JOIN public.opportunities AS o ON o.id = p.opportunity_id
        JOIN public.project_members AS m ON m.project_id = p.id AND m.ended_at IS NULL
        GROUP BY p.id, p.independent_team_limit, o.max_team_size
        HAVING count(*) > COALESCE(o.max_team_size, p.independent_team_limit)
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P2001', CONSTRAINT = 'rh004_team_capacity',
            MESSAGE = 'Existing team exceeds its authoritative capacity',
            HINT = 'Resolve active team sizes before applying RH-004';
    END IF;
END;
$body$;
"""

REVOKE_PUBLIC = """
REVOKE EXECUTE ON FUNCTION
    public.rh004_require_read_committed(),
    public.rh004_reject_truncate(),
    public.rh004_lock_team(bigint),
    public.rh004_assert_team_capacity(bigint),
    public.rh004_assert_active_leader(bigint),
    public.rh004_guard_opportunity(),
    public.rh004_guard_project(),
    public.rh004_lock_membership_write(),
    public.rh004_check_membership_capacity(),
    public.rh004_check_required_leader()
FROM PUBLIC;
"""


def upgrade() -> None:
    op.execute(PREFLIGHT)
    op.create_check_constraint(
        "ck_project_members_interval",
        "project_members",
        "ended_at >= joined_at",
        schema="public",
    )
    op.create_index(
        "ux_project_members_active_leader",
        "project_members",
        ["project_id"],
        unique=True,
        schema="public",
        postgresql_where=sa.text("ended_at IS NULL AND member_role = 'leader'"),
    )
    op.execute(SHARED_FUNCTIONS)
    op.execute(TEAM_FUNCTIONS)
    op.execute(OPPORTUNITY_TRIGGER)
    op.execute(PROJECT_TRIGGER)
    op.execute(MEMBERSHIP_TRIGGERS)
    op.execute(REVOKE_PUBLIC)


def downgrade() -> None:
    op.execute("""
    DROP TRIGGER rh004_block_truncate ON public.project_members;
    DROP TRIGGER rh004_member_required_leader ON public.project_members;
    DROP TRIGGER rh004_project_required_leader ON public.projects;
    DROP TRIGGER rh004_check_membership_capacity ON public.project_members;
    DROP TRIGGER rh004_lock_membership_write ON public.project_members;
    DROP TRIGGER rh004_block_truncate ON public.projects;
    DROP TRIGGER rh004_guard_project ON public.projects;
    DROP TRIGGER rh004_block_truncate ON public.opportunities;
    DROP TRIGGER rh004_guard_opportunity ON public.opportunities;

    DROP FUNCTION public.rh004_check_required_leader();
    DROP FUNCTION public.rh004_check_membership_capacity();
    DROP FUNCTION public.rh004_lock_membership_write();
    DROP FUNCTION public.rh004_guard_project();
    DROP FUNCTION public.rh004_guard_opportunity();
    DROP FUNCTION public.rh004_assert_active_leader(bigint);
    DROP FUNCTION public.rh004_assert_team_capacity(bigint);
    DROP FUNCTION public.rh004_lock_team(bigint);
    DROP FUNCTION public.rh004_reject_truncate();
    DROP FUNCTION public.rh004_require_read_committed();
    """)
    op.drop_index("ux_project_members_active_leader", table_name="project_members", schema="public")
    op.drop_constraint("ck_project_members_interval", "project_members", type_="check", schema="public")
