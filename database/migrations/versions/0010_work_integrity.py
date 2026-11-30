"""Enforce project dates, work lifecycles and active work relationships."""

from alembic import op

revision = "0010_work_integrity"
down_revision = "0009_integrity"
branch_labels = None
depends_on = None

COMPLETION_CHECK = (
    "(status = 'done' AND completed_at IS NOT NULL) "
    "OR (status NOT IN ('done', 'archived') AND completed_at IS NULL) "
    "OR status = 'archived'"
)
ADVISOR_INTERVAL_CHECK = "ended_at IS NULL OR ended_at >= assigned_at"


def upgrade() -> None:
    op.execute("""
        LOCK TABLE public.projects, public.project_members, public.project_advisors,
                   public.milestones, public.tasks, public.mentor_sessions
        IN SHARE ROW EXCLUSIVE MODE
    """)
    op.create_check_constraint(
        "ck_project_advisors_interval", "project_advisors", ADVISOR_INTERVAL_CHECK, schema="public"
    )
    op.create_check_constraint(
        "ck_tasks_completion", "tasks", COMPLETION_CHECK, schema="public"
    )
    op.execute("""
        DO $preflight$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM public.tasks AS t JOIN public.projects AS p ON p.id = t.project_id
                WHERE t.due_at < p.starts_at
            ) THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_project_start',
                    MESSAGE = 'Existing task deadlines precede project start';
            END IF;
            IF EXISTS (
                SELECT 1
                FROM public.milestones AS m JOIN public.projects AS p ON p.id = m.project_id
                WHERE m.due_at < p.starts_at
            ) THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_milestones_project_start',
                    MESSAGE = 'Existing milestone deadlines precede project start';
            END IF;
            IF EXISTS (
                SELECT 1
                FROM public.tasks AS t
                JOIN public.project_members AS m
                  ON (m.project_id, m.user_id) = (t.project_id, t.assignee_id)
                WHERE t.status IN ('todo', 'in_progress', 'review') AND m.ended_at IS NOT NULL
            ) THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_active_assignee',
                    MESSAGE = 'Existing ongoing tasks have inactive assignees';
            END IF;
            IF EXISTS (
                SELECT 1
                FROM public.mentor_sessions AS s
                JOIN public.project_advisors AS a
                  ON (a.project_id, a.advisor_id) = (s.project_id, s.advisor_id)
                WHERE s.status = 'scheduled' AND a.ended_at IS NOT NULL
            ) THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001',
                    CONSTRAINT = 'ri_mentor_sessions_active_advisor',
                    MESSAGE = 'Existing scheduled sessions have inactive advisors';
            END IF;
        END
        $preflight$;
    """)
    op.execute("""
        CREATE FUNCTION public.rh004_lock_work_project(work_project_id bigint, foreign_key_name text)
        RETURNS timestamptz
        LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $function$
        DECLARE
            project_start timestamptz;
        BEGIN
            PERFORM public.rh004_require_read_committed();
            SELECT starts_at INTO project_start
            FROM public.projects WHERE id = work_project_id
            FOR NO KEY UPDATE;
            -- An immediate FK can see parents inserted later by a writable CTE.
            -- Require a visible parent here to validate against its locked row.
            IF NOT FOUND AND work_project_id IS NOT NULL THEN
                RAISE EXCEPTION USING ERRCODE = '23503', CONSTRAINT = foreign_key_name,
                    MESSAGE = 'Work requires an existing project';
            END IF;
            RETURN project_start;
        END
        $function$;
    """)
    op.execute("""
        CREATE FUNCTION public.rh004_guard_task()
        RETURNS trigger
        LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $function$
        DECLARE
            project_start timestamptz;
            membership_end timestamptz;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_history',
                    MESSAGE = 'Tasks must be retained';
            ELSIF TG_OP = 'INSERT' THEN
                IF NEW.status IS NOT NULL AND NEW.status <> 'todo' THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_transition',
                        MESSAGE = 'New tasks must start in todo';
                END IF;
            ELSE
                IF (OLD.id, OLD.project_id) IS DISTINCT FROM (NEW.id, NEW.project_id) THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_scope',
                        MESSAGE = 'Task identity and project are immutable';
                END IF;
                IF NEW.status IS NOT NULL AND OLD.status <> NEW.status AND NOT (
                    (OLD.status IN ('todo', 'in_progress', 'review') AND
                        NEW.status IN ('todo', 'in_progress', 'review', 'done', 'cancelled', 'archived'))
                    OR (OLD.status = 'done' AND NEW.status IN ('todo', 'in_progress', 'review', 'archived'))
                    OR (OLD.status = 'cancelled' AND NEW.status = 'archived')
                ) THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_transition',
                        MESSAGE = 'Invalid task status transition';
                END IF;

                IF (OLD.status = 'archived' AND NEW IS DISTINCT FROM OLD)
                   OR (OLD.status IN ('done', 'cancelled') AND NEW.status IN (OLD.status, 'archived')
                       AND (NEW.title, NEW.priority, NEW.milestone_id, NEW.assignee_id,
                            NEW.due_at, NEW.completed_at)
                           IS DISTINCT FROM
                           (OLD.title, OLD.priority, OLD.milestone_id, OLD.assignee_id,
                            OLD.due_at, OLD.completed_at))
                   OR (NEW.status = 'archived' AND NEW.completed_at IS DISTINCT FROM OLD.completed_at)
                THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_history',
                        MESSAGE = 'Historical task fields must be preserved';
                END IF;
            END IF;

            project_start := public.rh004_lock_work_project(NEW.project_id, 'fk_tasks_project_id_projects');
            IF NEW.due_at < project_start THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_project_start',
                    MESSAGE = 'Task deadline precedes project start';
            END IF;
            IF NEW.status IN ('todo', 'in_progress', 'review')
                AND NEW.project_id IS NOT NULL AND NEW.assignee_id IS NOT NULL
            THEN
                SELECT ended_at INTO membership_end FROM public.project_members
                WHERE project_id = NEW.project_id AND user_id = NEW.assignee_id;
                IF NOT FOUND THEN
                    RAISE EXCEPTION USING ERRCODE = '23503',
                        CONSTRAINT = 'fk_tasks_project_id_assignee_id_project_members',
                        MESSAGE = 'Assigned tasks require an existing project membership';
                ELSIF membership_end IS NOT NULL THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_active_assignee',
                        MESSAGE = 'Ongoing tasks require an active assignee';
                END IF;
            END IF;
            RETURN NEW;
        END
        $function$;
    """)
    op.execute("""
        CREATE FUNCTION public.rh004_guard_milestone()
        RETURNS trigger
        LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $function$
        DECLARE
            project_start timestamptz;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_milestones_history',
                    MESSAGE = 'Milestones must be retained';
            ELSIF TG_OP = 'INSERT' THEN
                IF NEW.status IS NOT NULL AND NEW.status <> 'open' THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_milestones_transition',
                        MESSAGE = 'New milestones must start open';
                END IF;
            ELSE
                IF (OLD.id, OLD.project_id) IS DISTINCT FROM (NEW.id, NEW.project_id) THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_milestones_scope',
                        MESSAGE = 'Milestone identity and project are immutable';
                END IF;
                IF OLD.status <> 'open' AND NEW.status <> OLD.status THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_milestones_transition',
                        MESSAGE = 'Invalid milestone status transition';
                END IF;
                IF OLD.status <> 'open' AND NEW IS DISTINCT FROM OLD THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_milestones_history',
                        MESSAGE = 'Historical milestone fields must be preserved';
                END IF;
            END IF;

            project_start := public.rh004_lock_work_project(
                NEW.project_id, 'fk_milestones_project_id_projects'
            );
            IF NEW.due_at < project_start THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_milestones_project_start',
                    MESSAGE = 'Milestone deadline precedes project start';
            END IF;
            RETURN NEW;
        END
        $function$;
    """)
    op.execute("""
        CREATE FUNCTION public.rh004_guard_mentor_session()
        RETURNS trigger
        LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $function$
        DECLARE
            assignment_end timestamptz;
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_mentor_sessions_history',
                    MESSAGE = 'Mentor sessions must be retained';
            ELSIF TG_OP = 'INSERT' THEN
                IF NEW.status IS NOT NULL AND NEW.status <> 'scheduled' THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001',
                        CONSTRAINT = 'ri_mentor_sessions_transition',
                        MESSAGE = 'New mentor sessions must start scheduled';
                END IF;
            ELSE
                IF (OLD.id, OLD.project_id) IS DISTINCT FROM (NEW.id, NEW.project_id) THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_mentor_sessions_scope',
                        MESSAGE = 'Mentor session identity and project are immutable';
                END IF;
                IF OLD.status <> 'scheduled' AND NEW.status <> OLD.status THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001',
                        CONSTRAINT = 'ri_mentor_sessions_transition',
                        MESSAGE = 'Invalid mentor session status transition';
                END IF;
                IF (OLD.status <> 'scheduled' OR NEW.status <> 'scheduled') AND (
                    (NEW.advisor_id, NEW.scheduled_at) IS DISTINCT FROM
                        (OLD.advisor_id, OLD.scheduled_at)
                    OR (OLD.status = 'cancelled' AND NEW.feedback IS DISTINCT FROM OLD.feedback)
                ) THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_mentor_sessions_history',
                        MESSAGE = 'Historical mentor session fields must be preserved';
                END IF;
            END IF;

            PERFORM public.rh004_lock_work_project(
                NEW.project_id, 'fk_mentor_sessions_project_id_advisor_id_project_advisors'
            );
            IF NEW.status = 'scheduled' AND NEW.project_id IS NOT NULL AND NEW.advisor_id IS NOT NULL THEN
                SELECT ended_at INTO assignment_end FROM public.project_advisors
                WHERE project_id = NEW.project_id AND advisor_id = NEW.advisor_id;
                IF NOT FOUND THEN
                    RAISE EXCEPTION USING ERRCODE = '23503',
                        CONSTRAINT = 'fk_mentor_sessions_project_id_advisor_id_project_advisors',
                        MESSAGE = 'Scheduled sessions require an existing advisor assignment';
                ELSIF assignment_end IS NOT NULL THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001',
                        CONSTRAINT = 'ri_mentor_sessions_active_advisor',
                        MESSAGE = 'Scheduled sessions require an active advisor';
                END IF;
            END IF;
            RETURN NEW;
        END
        $function$;
    """)
    op.execute("""
        CREATE FUNCTION public.rh004_guard_advisor_assignment()
        RETURNS trigger
        LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $function$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_project_advisors_history',
                    MESSAGE = 'Advisor assignments must be retained';
            END IF;
            IF TG_OP = 'UPDATE' AND
                (OLD.project_id, OLD.advisor_id) IS DISTINCT FROM (NEW.project_id, NEW.advisor_id)
            THEN
                RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_project_advisors_scope',
                    MESSAGE = 'Advisor assignment keys are immutable';
            END IF;
            PERFORM public.rh004_lock_work_project(
                NEW.project_id, 'fk_project_advisors_project_id_projects'
            );
            RETURN NEW;
        END
        $function$;
    """)
    op.execute("""
        CREATE FUNCTION public.rh004_validate_relationship_activity()
        RETURNS trigger
        LANGUAGE plpgsql VOLATILE SECURITY INVOKER
        SET search_path = pg_catalog, pg_temp
        SET row_security = off
        AS $function$
        BEGIN
            -- The corresponding BEFORE write already holds the project lock.
            -- Read the final rows since multiple events can be queued for one relationship.
            IF TG_TABLE_NAME = 'project_members' THEN
                IF EXISTS (
                    SELECT 1 FROM public.project_members AS m
                    JOIN public.tasks AS t
                      ON (t.project_id, t.assignee_id) = (m.project_id, m.user_id)
                    WHERE (m.project_id, m.user_id) = (NEW.project_id, NEW.user_id)
                      AND m.ended_at IS NOT NULL AND t.status IN ('todo', 'in_progress', 'review')
                ) THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_tasks_active_assignee',
                        MESSAGE = 'Resolve ongoing tasks before ending membership';
                END IF;
            ELSE
                IF EXISTS (
                    SELECT 1 FROM public.project_advisors AS a
                    JOIN public.mentor_sessions AS s
                      ON (s.project_id, s.advisor_id) = (a.project_id, a.advisor_id)
                    WHERE (a.project_id, a.advisor_id) = (NEW.project_id, NEW.advisor_id)
                      AND a.ended_at IS NOT NULL AND s.status = 'scheduled'
                ) THEN
                    RAISE EXCEPTION USING ERRCODE = 'P2001',
                        CONSTRAINT = 'ri_mentor_sessions_active_advisor',
                        MESSAGE = 'Resolve scheduled sessions before ending advisor assignment';
                END IF;
            END IF;
            RETURN NULL;
        END
        $function$;
    """)
    for table, trigger_function in WORK_GUARDS:
        op.execute(f"""
            CREATE TRIGGER {table}_rh004_write
            BEFORE INSERT OR UPDATE OR DELETE ON public.{table}
            FOR EACH ROW EXECUTE FUNCTION public.{trigger_function}()
        """)
        op.execute(f"""
            CREATE TRIGGER {table}_rh004_truncate
            BEFORE TRUNCATE ON public.{table}
            FOR EACH STATEMENT EXECUTE FUNCTION public.rh004_reject_truncate()
        """)
    for table in ("project_members", "project_advisors"):
        op.execute(f"""
            CREATE CONSTRAINT TRIGGER {table}_rh004_active_work
            AFTER UPDATE ON public.{table}
            DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW WHEN (OLD.ended_at IS DISTINCT FROM NEW.ended_at)
            EXECUTE FUNCTION public.rh004_validate_relationship_activity()
        """)

    op.execute("""
        REVOKE EXECUTE ON FUNCTION
            public.rh004_lock_work_project(bigint, text),
            public.rh004_guard_task(),
            public.rh004_guard_milestone(),
            public.rh004_guard_mentor_session(),
            public.rh004_guard_advisor_assignment(),
            public.rh004_validate_relationship_activity()
        FROM PUBLIC
    """)


WORK_GUARDS = (
    ("tasks", "rh004_guard_task"),
    ("milestones", "rh004_guard_milestone"),
    ("mentor_sessions", "rh004_guard_mentor_session"),
    ("project_advisors", "rh004_guard_advisor_assignment"),
)


def downgrade() -> None:
    for table in ("project_advisors", "project_members"):
        op.execute(f"DROP TRIGGER {table}_rh004_active_work ON public.{table}")
    for table, _ in reversed(WORK_GUARDS):
        op.execute(f"DROP TRIGGER {table}_rh004_truncate ON public.{table}")
        op.execute(f"DROP TRIGGER {table}_rh004_write ON public.{table}")
    op.execute("DROP FUNCTION public.rh004_validate_relationship_activity()")
    for _, trigger_function in reversed(WORK_GUARDS):
        op.execute(f"DROP FUNCTION public.{trigger_function}()")
    op.execute("DROP FUNCTION public.rh004_lock_work_project(bigint, text)")
    op.drop_constraint("ck_tasks_completion", "tasks", type_="check", schema="public")
    op.drop_constraint(
        "ck_project_advisors_interval", "project_advisors", type_="check", schema="public"
    )
