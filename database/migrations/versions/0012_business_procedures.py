"""Install transaction-owned ResearchHub business procedures."""

from alembic import op

revision = "0012_business_procedures"
down_revision = "0011_finance_applications"
branch_labels = None
depends_on = None

HELPERS = """
CREATE FUNCTION public.rh006_actor_id(lock_account boolean DEFAULT false)
RETURNS bigint LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = off
AS $body$
DECLARE
    actor_text text;
    actor bigint;
BEGIN
    PERFORM public.rh004_require_read_committed();
    actor_text := current_setting('researchhub.actor_id', true);
    IF actor_text IS NULL OR actor_text COLLATE "C" !~ '^[1-9][0-9]{0,18}$' THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'An active actor is required';
    END IF;
    IF actor_text::numeric > 9223372036854775807 THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'An active actor is required';
    END IF;
    actor := actor_text::bigint;

    IF lock_account THEN
        PERFORM 1 FROM public.users u WHERE u.id = actor AND u.is_active FOR SHARE OF u;
    ELSE
        PERFORM 1 FROM public.users u WHERE u.id = actor AND u.is_active;
    END IF;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'An active actor is required';
    END IF;
    RETURN actor;
END;
$body$;

CREATE FUNCTION public.rh006_has_role(
    subject_id bigint, accepted_codes text[], lock_grant boolean DEFAULT false
)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = off
AS $body$
BEGIN
    IF lock_grant THEN
        PERFORM 1
        FROM public.user_roles ur JOIN public.roles r ON r.id = ur.role_id
        WHERE ur.user_id = subject_id AND r.code = ANY (accepted_codes)
        ORDER BY r.id
        LIMIT 1
        FOR SHARE OF ur, r;
    ELSE
        PERFORM 1
        FROM public.user_roles ur JOIN public.roles r ON r.id = ur.role_id
        WHERE ur.user_id = subject_id AND r.code = ANY (accepted_codes);
    END IF;
    RETURN FOUND;
END;
$body$;

CREATE FUNCTION public.rh006_lock_led_project(target_project bigint, actor bigint)
RETURNS void LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = off
AS $body$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.project_members m
        WHERE m.project_id = target_project AND m.user_id = actor
          AND m.ended_at IS NULL AND m.member_role = 'leader'
    ) THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Project scope is not accessible';
    END IF;

    PERFORM public.rh004_lock_team(target_project);
    PERFORM public.rh006_actor_id(true);
    IF NOT EXISTS (
        SELECT 1 FROM public.project_members m
        WHERE m.project_id = target_project AND m.user_id = actor
          AND m.ended_at IS NULL AND m.member_role = 'leader'
    ) THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Project scope is not accessible';
    END IF;
END;
$body$;
"""

CREATE_PROJECT = """
CREATE PROCEDURE public.sp_create_project(
    IN title text, IN summary text, IN starts_at timestamptz, IN target_end_at timestamptz,
    IN opportunity_id bigint, IN independent_team_limit integer, OUT project_id bigint
)
LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = off
AS $body$
DECLARE
    actor bigint := public.rh006_actor_id();
    is_student boolean := public.rh006_has_role(actor, ARRAY['student']);
    linked_opportunity record;
    created_on timestamptz;
BEGIN
    IF NOT is_student AND NOT public.rh006_has_role(actor, ARRAY['coordinator']) THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Project creation is not permitted';
    END IF;

    IF title IS NULL OR title !~ '[^[:space:]]'
       OR summary IS NULL OR summary !~ '[^[:space:]]'
       OR starts_at IS NULL OR NOT isfinite(starts_at)
       OR (target_end_at IS NOT NULL AND (NOT isfinite(target_end_at) OR target_end_at < starts_at))
       OR (opportunity_id IS NULL AND (independent_team_limit IS NULL OR independent_team_limit <= 0))
       OR (opportunity_id IS NOT NULL AND (opportunity_id <= 0 OR independent_team_limit IS NOT NULL))
    THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Invalid project parameters';
    END IF;

    IF opportunity_id IS NOT NULL THEN
        SELECT o.coordinator_id, o.status, o.opens_at, o.closes_at INTO linked_opportunity
        FROM public.opportunities o
        WHERE o.id = sp_create_project.opportunity_id
          AND (o.coordinator_id = actor OR (is_student AND o.status IN ('open', 'closed')))
        FOR NO KEY UPDATE OF o;
        IF NOT FOUND THEN
            RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Opportunity scope is not accessible';
        END IF;

        PERFORM public.rh006_actor_id(true);
        IF NOT (linked_opportunity.status IN ('open', 'closed')
                AND public.rh006_has_role(actor, ARRAY['student'], true))
           AND NOT (linked_opportunity.coordinator_id = actor
                    AND public.rh006_has_role(actor, ARRAY['coordinator'], true))
        THEN
            RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Opportunity scope is not accessible';
        END IF;

        created_on := clock_timestamp();
        IF linked_opportunity.status <> 'open' OR created_on < linked_opportunity.opens_at
           OR created_on >= linked_opportunity.closes_at
        THEN
            RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_project_window',
                MESSAGE = 'Linked project creation requires an open opportunity window';
        END IF;
    ELSE
        PERFORM public.rh006_actor_id(true);
        IF NOT public.rh006_has_role(actor, ARRAY['student', 'coordinator'], true) THEN
            RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Project creation is not permitted';
        END IF;
        created_on := clock_timestamp();
    END IF;

    -- Both rows must exist at the end of the statement when the caller
    -- chooses immediate checking for the RH-004 leader constraint.
    WITH created_project AS (
        INSERT INTO public.projects (
            opportunity_id, created_by, title, summary, starts_at, target_end_at,
            status, independent_team_limit, created_at
        )
        VALUES (
            sp_create_project.opportunity_id, actor, sp_create_project.title, sp_create_project.summary,
            sp_create_project.starts_at, sp_create_project.target_end_at,
            'planning', sp_create_project.independent_team_limit, created_on
        )
        RETURNING id
    )
    INSERT INTO public.project_members AS m (project_id, user_id, member_role, joined_at)
    SELECT p.id, actor, 'leader', created_on FROM created_project p
    RETURNING m.project_id INTO project_id;

    INSERT INTO public.audit_logs (actor_id, action, entity_type, entity_id, occurred_at, new_data)
    VALUES (
        actor, 'project_created', 'project', project_id, created_on,
        jsonb_build_object('status', 'planning', 'opportunity_id', opportunity_id)
    );
END;
$body$;
"""

SUBMIT_APPLICATION = """
CREATE PROCEDURE public.sp_submit_application(IN project_id bigint, OUT application_id bigint)
LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = off
AS $body$
DECLARE
    actor bigint := public.rh006_actor_id();
    project_scope record;
    submission_time timestamptz;
BEGIN
    IF project_id IS NULL OR project_id <= 0 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Project identifier must be positive';
    END IF;

    PERFORM public.rh006_lock_led_project(project_id, actor);
    SELECT p.status, p.opportunity_id, o.status AS opportunity_status, o.opens_at, o.closes_at
        INTO project_scope
    FROM public.projects p LEFT JOIN public.opportunities o ON o.id = p.opportunity_id
    WHERE p.id = sp_submit_application.project_id;

    IF project_scope.opportunity_id IS NULL OR project_scope.status NOT IN ('planning', 'active') THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_application_project',
            MESSAGE = 'Applications require a linked planning or active project';
    END IF;

    submission_time := clock_timestamp();
    IF project_scope.opportunity_status <> 'open' OR submission_time < project_scope.opens_at
       OR submission_time >= project_scope.closes_at THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_application_window',
            MESSAGE = 'Application must be submitted within the open opportunity window';
    END IF;

    -- The RH-004 INSERT guard rechecks capacity and admission under these locks.
    IF EXISTS (
        SELECT 1 FROM public.applications a
        WHERE a.project_id = sp_submit_application.project_id
          AND a.opportunity_id = project_scope.opportunity_id
    ) THEN
        RAISE EXCEPTION USING ERRCODE = '23505', CONSTRAINT = 'uq_applications_project_id_opportunity_id',
            MESSAGE = 'The project already has an application for this opportunity';
    END IF;
    INSERT INTO public.applications (project_id, opportunity_id, submitted_by, submitted_at, status)
    VALUES (sp_submit_application.project_id, project_scope.opportunity_id, actor, submission_time, 'submitted')
    RETURNING id INTO application_id;

    INSERT INTO public.audit_logs (actor_id, action, entity_type, entity_id, occurred_at, new_data)
    VALUES (
        actor, 'application_submitted', 'application', application_id, submission_time,
        jsonb_build_object('project_id', project_id, 'opportunity_id', project_scope.opportunity_id, 'status', 'submitted')
    );
END;
$body$;
"""

ADD_PROJECT_MEMBER = """
CREATE PROCEDURE public.sp_add_project_member(
    IN project_id bigint, IN candidate_id bigint, OUT member_user_id bigint
)
LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = off
AS $body$
DECLARE
    actor bigint := public.rh006_actor_id();
    prior_end timestamptz;
    reactivated boolean;
    added_on timestamptz;
BEGIN
    IF project_id IS NULL OR project_id <= 0 OR candidate_id IS NULL OR candidate_id <= 0 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Project and candidate identifiers must be positive';
    END IF;

    PERFORM public.rh006_lock_led_project(project_id, actor);
    IF NOT EXISTS (
        SELECT 1 FROM public.projects p WHERE p.id = sp_add_project_member.project_id AND p.status = 'active'
    ) THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_member_project_state',
            MESSAGE = 'Adding a team member requires an active project';
    END IF;

    SELECT m.ended_at INTO prior_end
    FROM public.project_members m
    WHERE m.project_id = sp_add_project_member.project_id AND m.user_id = candidate_id
    FOR NO KEY UPDATE OF m;
    reactivated := FOUND;
    IF reactivated AND prior_end IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '23505', CONSTRAINT = 'pk_project_members',
            MESSAGE = 'The project already has this active member';
    END IF;

    PERFORM 1 FROM public.users u WHERE u.id = candidate_id AND u.is_active FOR SHARE OF u;
    IF NOT FOUND OR NOT public.rh006_has_role(candidate_id, ARRAY['student'], true) THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'Eligible candidate is unavailable';
    END IF;

    added_on := clock_timestamp();
    IF reactivated THEN
        UPDATE public.project_members m SET member_role = 'member', ended_at = NULL
        WHERE m.project_id = sp_add_project_member.project_id AND m.user_id = candidate_id;
    ELSE
        INSERT INTO public.project_members (project_id, user_id, member_role, joined_at)
        VALUES (sp_add_project_member.project_id, candidate_id, 'member', added_on);
    END IF;
    -- RH-004 validates the resulting count against the locked authoritative limit.
    member_user_id := candidate_id;
    INSERT INTO public.audit_logs (actor_id, action, entity_type, entity_id, occurred_at, new_data)
    VALUES (
        actor, 'member_added', 'project', project_id, added_on,
        jsonb_build_object('member_user_id', member_user_id, 'reactivated', reactivated)
    );
END;
$body$;
"""

UPDATE_TASK_STATUS = """
CREATE PROCEDURE public.sp_update_task_status(
    IN task_id bigint, IN expected_status text, IN new_status text, OUT applied_status text
)
LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = off
AS $body$
DECLARE
    actor bigint := public.rh006_actor_id();
    scope_project bigint;
    current_project_status text;
    current_task record;
    member_kind text;
    changed_on timestamptz;
    task_states constant text[] := ARRAY['todo', 'in_progress', 'review', 'done', 'cancelled', 'archived'];
BEGIN
    IF task_id IS NULL OR task_id <= 0
       OR expected_status IS NULL OR NOT (expected_status = ANY (task_states))
       OR new_status IS NULL OR NOT (new_status = ANY (task_states))
    THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Invalid task status parameters';
    END IF;

    SELECT t.project_id INTO scope_project
    FROM public.tasks t JOIN public.project_members m ON m.project_id = t.project_id
    WHERE t.id = task_id AND m.user_id = actor AND m.ended_at IS NULL
      AND (m.member_role = 'leader' OR t.assignee_id = actor);
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Task scope is not accessible';
    END IF;

    SELECT p.status INTO current_project_status
    FROM public.projects p WHERE p.id = scope_project FOR NO KEY UPDATE OF p;
    SELECT t.status, t.assignee_id, t.completed_at INTO current_task
    FROM public.tasks t WHERE t.id = task_id AND t.project_id = scope_project
    FOR NO KEY UPDATE OF t;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Task scope is not accessible';
    END IF;

    PERFORM public.rh006_actor_id(true);
    SELECT m.member_role INTO member_kind FROM public.project_members m
    WHERE m.project_id = scope_project AND m.user_id = actor AND m.ended_at IS NULL;
    IF NOT FOUND OR (member_kind <> 'leader' AND (
        current_task.assignee_id IS DISTINCT FROM actor OR new_status IN ('cancelled', 'archived')
    )) THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Task status change is not permitted';
    END IF;

    IF current_project_status <> 'active' THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_task_project_state',
            MESSAGE = 'Task status changes require an active project';
    END IF;
    IF current_task.status <> expected_status THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_stale_task_status',
            MESSAGE = 'The expected task status is no longer current';
    END IF;
    IF current_task.status = new_status THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_task_status_unchanged',
            MESSAGE = 'Task status must change';
    END IF;

    changed_on := clock_timestamp();
    -- Allowed transitions are enforced by the RH-004 task guard.
    UPDATE public.tasks t
    SET status = new_status, updated_at = changed_on,
        completed_at = CASE new_status WHEN 'done' THEN changed_on
                            WHEN 'archived' THEN current_task.completed_at ELSE NULL END
    WHERE t.id = task_id
    RETURNING t.status INTO applied_status;

    INSERT INTO public.audit_logs (actor_id, action, entity_type, entity_id, occurred_at, old_data, new_data)
    VALUES (
        actor, 'task_status_changed', 'task', task_id, changed_on,
        jsonb_build_object('status', current_task.status), jsonb_build_object('status', applied_status)
    );
END;
$body$;
"""

APPROVE_EXPENSE = """
CREATE PROCEDURE public.sp_approve_expense(
    IN expense_id bigint, OUT expense_status text, OUT remaining_amount numeric(14,2)
)
LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = off
AS $body$
DECLARE
    actor bigint := public.rh006_actor_id();
    scope_budget bigint;
    scope_opportunity bigint;
    target_expense record;
    available_amount numeric;
    decision_time timestamptz;
BEGIN
    IF NOT public.rh006_has_role(actor, ARRAY['coordinator']) THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Expense approval is not permitted';
    END IF;
    IF expense_id IS NULL OR expense_id <= 0 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Expense identifier must be positive';
    END IF;

    SELECT b.id, o.id INTO scope_budget, scope_opportunity
    FROM public.expenses e JOIN public.budgets b ON b.id = e.budget_id
    JOIN public.projects p ON p.id = b.project_id
    JOIN public.opportunities o ON o.id = p.opportunity_id
    WHERE e.id = expense_id AND o.coordinator_id = actor;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Expense approval is not permitted';
    END IF;

    -- Hold opportunity ownership stable, then serialize budget before expense.
    PERFORM 1 FROM public.opportunities o
    WHERE o.id = scope_opportunity AND o.coordinator_id = actor
    FOR SHARE OF o;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Expense approval is not permitted';
    END IF;
    PERFORM 1 FROM public.budgets b WHERE b.id = scope_budget FOR NO KEY UPDATE OF b;
    PERFORM 1 FROM public.expenses e
    WHERE e.id = expense_id AND e.budget_id = scope_budget FOR NO KEY UPDATE OF e;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Expense approval is not permitted';
    END IF;
    PERFORM public.rh006_actor_id(true);
    IF NOT public.rh006_has_role(actor, ARRAY['coordinator'], true) THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Expense approval is not permitted';
    END IF;

    SELECT e.status, e.requester_id, e.amount, e.submitted_at INTO target_expense
    FROM public.expenses e WHERE e.id = expense_id;
    IF target_expense.requester_id = actor THEN
        RAISE EXCEPTION USING ERRCODE = '42501', CONSTRAINT = 'rh006_expense_self_approval',
            MESSAGE = 'Expense approval is not permitted';
    END IF;
    IF target_expense.status <> 'pending' THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_expense_state',
            MESSAGE = 'Expense approval requires a pending expense';
    END IF;

    -- A fresh statement after the locks sees earlier committed approvals.
    SELECT b.allocated_amount - COALESCE((
        SELECT sum(e.amount) FROM public.expenses e WHERE e.budget_id = b.id AND e.status = 'approved'
    ), 0) INTO available_amount
    FROM public.budgets b WHERE b.id = scope_budget;
    IF target_expense.amount > available_amount THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_expense_insufficient_budget',
            MESSAGE = 'Expense exceeds the available allocation';
    END IF;

    decision_time := clock_timestamp();
    IF target_expense.submitted_at > decision_time THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh006_expense_submission_time',
            MESSAGE = 'Expense approval requires a current submission';
    END IF;
    UPDATE public.expenses e SET status = 'approved', decided_by = actor, decided_at = decision_time
    WHERE e.id = expense_id
    RETURNING e.status INTO expense_status;
    remaining_amount := (available_amount - target_expense.amount)::numeric(14,2);

    INSERT INTO public.audit_logs (actor_id, action, entity_type, entity_id, occurred_at, old_data, new_data)
    VALUES (
        actor, 'expense_approved', 'expense', expense_id, decision_time,
        jsonb_build_object('status', 'pending'),
        jsonb_build_object('status', expense_status, 'budget_id', scope_budget)
    );
END;
$body$;
"""

PROCEDURES = (
    "sp_create_project(text, text, timestamptz, timestamptz, bigint, integer)",
    "sp_submit_application(bigint)",
    "sp_add_project_member(bigint, bigint)",
    "sp_update_task_status(bigint, text, text)",
    "sp_approve_expense(bigint)",
)
FUNCTIONS = (
    "rh006_actor_id(boolean)",
    "rh006_has_role(bigint, text[], boolean)",
    "rh006_lock_led_project(bigint, bigint)",
)


def upgrade() -> None:
    for definition in (HELPERS, CREATE_PROJECT, SUBMIT_APPLICATION, ADD_PROJECT_MEMBER,
                       UPDATE_TASK_STATUS, APPROVE_EXPENSE):
        op.execute(definition)
    for procedure in PROCEDURES:
        op.execute(f"REVOKE EXECUTE ON PROCEDURE public.{procedure} FROM PUBLIC")
    for function in FUNCTIONS:
        op.execute(f"REVOKE EXECUTE ON FUNCTION public.{function} FROM PUBLIC")


def downgrade() -> None:
    for procedure in reversed(PROCEDURES):
        op.execute(f"DROP PROCEDURE public.{procedure}")
    for function in reversed(FUNCTIONS):
        op.execute(f"DROP FUNCTION public.{function}")
