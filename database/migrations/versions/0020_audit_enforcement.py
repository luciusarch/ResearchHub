"""Validate the five existing event contracts and expose only audit metadata."""

from alembic import op

revision = "0020_audit_enforcement"
down_revision = "0019_production_masking"
branch_labels = None
depends_on = None

VALIDATORS = """
CREATE FUNCTION rh_private.audit_positive_id(value jsonb) RETURNS boolean
LANGUAGE sql IMMUTABLE STRICT SECURITY INVOKER PARALLEL SAFE
SET search_path = pg_catalog, pg_temp
RETURN jsonb_typeof(value) = 'number'
    AND (value #>> '{}') COLLATE pg_catalog."C" ~ '^[1-9][0-9]{0,18}$'
    AND (length(value #>> '{}') < 19 OR (value #>> '{}') COLLATE pg_catalog."C" <= '9223372036854775807');

CREATE FUNCTION rh_private.audit_violation(
    event_action text, event_entity text, actor bigint, entity bigint, event_time timestamptz,
    before_data jsonb, after_data jsonb
) RETURNS text LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
AS $validation$
DECLARE
    expected_entity text;
    after_keys text[];
    has_previous_status boolean := false;
    task_states constant text[] := ARRAY['todo', 'in_progress', 'review', 'done', 'cancelled', 'archived'];
BEGIN
    CASE event_action
        WHEN 'project_created' THEN
            expected_entity := 'project'; after_keys := ARRAY['status', 'opportunity_id'];
        WHEN 'application_submitted' THEN
            expected_entity := 'application'; after_keys := ARRAY['project_id', 'opportunity_id', 'status'];
        WHEN 'member_added' THEN
            expected_entity := 'project'; after_keys := ARRAY['member_user_id', 'reactivated'];
        WHEN 'task_status_changed' THEN
            expected_entity := 'task'; after_keys := ARRAY['status']; has_previous_status := true;
        WHEN 'expense_approved' THEN
            expected_entity := 'expense'; after_keys := ARRAY['status', 'budget_id']; has_previous_status := true;
        ELSE RETURN 'action';
    END CASE;
    IF event_entity IS DISTINCT FROM expected_entity THEN RETURN 'entity_type'; END IF;
    IF actor IS NULL OR actor <= 0 THEN RETURN 'actor_id'; END IF;
    IF entity IS NULL OR entity <= 0 THEN RETURN 'entity_id'; END IF;
    IF event_time IS NULL OR NOT isfinite(event_time) THEN RETURN 'occurred_at'; END IF;

    IF coalesce(octet_length(before_data::text),0) + coalesce(octet_length(after_data::text),0) > 512
    THEN RETURN 'payload_size'; END IF;
    IF jsonb_typeof(after_data) IS DISTINCT FROM 'object' THEN RETURN 'new_object'; END IF;
    IF NOT (after_data ?& after_keys) OR after_data - after_keys <> '{}'::jsonb THEN RETURN 'new_keys'; END IF;
    IF has_previous_status THEN
        IF jsonb_typeof(before_data) IS DISTINCT FROM 'object' THEN RETURN 'old_object'; END IF;
        IF NOT (before_data ? 'status') OR before_data - 'status' <> '{}'::jsonb THEN RETURN 'old_keys'; END IF;
    ELSIF before_data IS NOT NULL THEN
        RETURN 'unexpected_old';
    END IF;

    CASE event_action
        WHEN 'project_created' THEN
            IF after_data -> 'status' IS DISTINCT FROM '"planning"'::jsonb THEN RETURN 'status'; END IF;
            IF after_data -> 'opportunity_id' <> 'null'::jsonb
               AND rh_private.audit_positive_id(after_data -> 'opportunity_id') IS DISTINCT FROM true
            THEN RETURN 'payload_id'; END IF;
        WHEN 'application_submitted' THEN
            IF after_data -> 'status' IS DISTINCT FROM '"submitted"'::jsonb THEN RETURN 'status'; END IF;
            IF rh_private.audit_positive_id(after_data -> 'project_id') IS DISTINCT FROM true
               OR rh_private.audit_positive_id(after_data -> 'opportunity_id') IS DISTINCT FROM true
            THEN RETURN 'payload_id'; END IF;
        WHEN 'member_added' THEN
            IF rh_private.audit_positive_id(after_data -> 'member_user_id') IS DISTINCT FROM true
            THEN RETURN 'payload_id'; END IF;
            IF jsonb_typeof(after_data -> 'reactivated') IS DISTINCT FROM 'boolean' THEN RETURN 'boolean'; END IF;
        WHEN 'task_status_changed' THEN
            IF NOT coalesce(before_data ->> 'status' = ANY (task_states), false)
               OR NOT coalesce(after_data ->> 'status' = ANY (task_states), false)
               OR before_data -> 'status' = after_data -> 'status'
            THEN RETURN 'status'; END IF;
        WHEN 'expense_approved' THEN
            IF before_data -> 'status' IS DISTINCT FROM '"pending"'::jsonb
               OR after_data -> 'status' IS DISTINCT FROM '"approved"'::jsonb
            THEN RETURN 'status'; END IF;
            IF rh_private.audit_positive_id(after_data -> 'budget_id') IS DISTINCT FROM true
            THEN RETURN 'payload_id'; END IF;
    END CASE;
    RETURN NULL;
END
$validation$
"""

PREFLIGHT = """
LOCK TABLE public.audit_logs IN SHARE ROW EXCLUSIVE MODE;
DO $preflight$
DECLARE
    counts jsonb;
BEGIN
    SELECT jsonb_object_agg(category, row_count) INTO counts
    FROM (
        SELECT category, count(*) AS row_count
        FROM (
            SELECT coalesce(rh_private.audit_violation(
                       a.action, a.entity_type, a.actor_id, a.entity_id, a.occurred_at, a.old_data, a.new_data
                   ), CASE
                       WHEN a.entity_type = 'project'
                            AND NOT EXISTS (SELECT FROM public.projects p WHERE p.id = a.entity_id) THEN 'entity_missing'
                       WHEN a.entity_type = 'application'
                            AND NOT EXISTS (SELECT FROM public.applications t WHERE t.id = a.entity_id) THEN 'entity_missing'
                       WHEN a.entity_type = 'task'
                            AND NOT EXISTS (SELECT FROM public.tasks t WHERE t.id = a.entity_id) THEN 'entity_missing'
                       WHEN a.entity_type = 'expense'
                            AND NOT EXISTS (SELECT FROM public.expenses t WHERE t.id = a.entity_id) THEN 'entity_missing'
                   END) AS category
            FROM public.audit_logs AS a
        ) AS classified
        WHERE category IS NOT NULL
        GROUP BY category
    ) AS totals;
    IF counts IS NOT NULL THEN
        RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = 'rh010_audit_history',
            MESSAGE = 'Audit history violates the RH-010 event contract', DETAIL = counts::text;
    END IF;
END
$preflight$
"""

INSERT_GUARD = """
CREATE FUNCTION rh_private.guard_audit_insert() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
SET row_security = on
AS $guard$
DECLARE
    violation text;
    consistent boolean;
BEGIN
    IF current_user <> 'rh_command' OR
       (NEW.actor_id = rh_private.actor_id()) IS DISTINCT FROM true
    THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Audit insertion requires the authorized command actor';
    END IF;
    violation := rh_private.audit_violation(
        NEW.action, NEW.entity_type, NEW.actor_id, NEW.entity_id, NEW.occurred_at, NEW.old_data, NEW.new_data
    );
    IF violation IS NOT NULL THEN
        RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = 'rh010_audit_event',
            MESSAGE = 'Invalid audit event', DETAIL = violation;
    END IF;
    IF NEW.occurred_at < statement_timestamp() OR NEW.occurred_at > clock_timestamp() THEN
        RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = 'rh010_audit_clock',
            MESSAGE = 'Audit event timestamp is outside the command';
    END IF;

    -- Read the rows already mutated under the original RH-006/RH-009 locks.
    -- No extra row-locking clauses or changes to the business lock order.
    CASE NEW.action
        WHEN 'project_created' THEN
            SELECT EXISTS (
                SELECT FROM public.projects p
                WHERE p.id = NEW.entity_id AND p.created_by = NEW.actor_id AND p.created_at = NEW.occurred_at
                  AND p.status = NEW.new_data ->> 'status'
                  AND p.opportunity_id IS NOT DISTINCT FROM (NEW.new_data ->> 'opportunity_id')::bigint
            ) INTO consistent;
        WHEN 'application_submitted' THEN
            SELECT EXISTS (
                SELECT FROM public.applications a
                WHERE a.id = NEW.entity_id AND a.submitted_by = NEW.actor_id AND a.submitted_at = NEW.occurred_at
                  AND a.status = NEW.new_data ->> 'status'
                  AND a.project_id = (NEW.new_data ->> 'project_id')::bigint
                  AND a.opportunity_id = (NEW.new_data ->> 'opportunity_id')::bigint
                  AND rh_private.member_of(a.project_id, true)
            ) INTO consistent;
        WHEN 'member_added' THEN
            SELECT EXISTS (
                SELECT FROM public.project_members m
                WHERE m.project_id = NEW.entity_id AND m.user_id = (NEW.new_data ->> 'member_user_id')::bigint
                  AND m.member_role = 'member' AND m.ended_at IS NULL AND rh_private.member_of(m.project_id, true)
                  AND ((NEW.new_data ->> 'reactivated')::boolean OR m.joined_at = NEW.occurred_at)
            ) INTO consistent;
        WHEN 'task_status_changed' THEN
            SELECT EXISTS (
                SELECT FROM public.tasks t
                WHERE t.id = NEW.entity_id AND t.updated_at = NEW.occurred_at AND t.status = NEW.new_data ->> 'status'
                  AND (rh_private.member_of(t.project_id, true)
                       OR (t.assignee_id = NEW.actor_id AND rh_private.member_of(t.project_id, false)))
            ) INTO consistent;
        WHEN 'expense_approved' THEN
            SELECT EXISTS (
                SELECT FROM public.expenses e JOIN public.budgets b ON b.id = e.budget_id
                WHERE e.id = NEW.entity_id AND e.status = 'approved' AND e.decided_by = NEW.actor_id
                  AND e.decided_at = NEW.occurred_at AND e.budget_id = (NEW.new_data ->> 'budget_id')::bigint
                  AND rh_private.project_access(b.project_id, 'coordination')
            ) INTO consistent;
    END CASE;
    IF consistent IS DISTINCT FROM true THEN
        RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = 'rh010_audit_entity',
            MESSAGE = 'Audit event does not match the command record';
    END IF;
    RETURN NEW;
END
$guard$;

CREATE FUNCTION rh_private.reject_audit_mutation() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
AS $guard$
BEGIN
    RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Audit history is append-only';
END
$guard$
"""

VALIDATOR_SIGNATURES = ("audit_positive_id(jsonb)",
                        "audit_violation(text, text, bigint, bigint, timestamptz, jsonb, jsonb)")
GUARD_SIGNATURES = ("guard_audit_insert()", "reject_audit_mutation()")
COMMAND_COLUMNS = {
    "projects": "created_at, created_by",
    "applications": "status, submitted_at, submitted_by",
    "project_members": "joined_at",
    "tasks": "updated_at",
    "expenses": "decided_by, decided_at",
}
METADATA = "id, actor_id, action, entity_type, entity_id, occurred_at"


def upgrade() -> None:
    op.execute(VALIDATORS)
    for signature in VALIDATOR_SIGNATURES:
        op.execute(f"REVOKE EXECUTE ON FUNCTION rh_private.{signature} FROM PUBLIC")
        op.execute(f"ALTER FUNCTION rh_private.{signature} OWNER TO rh_owner")
    op.execute(PREFLIGHT)

    for signature in VALIDATOR_SIGNATURES:
        op.execute(f"GRANT EXECUTE ON FUNCTION rh_private.{signature} TO rh_command")
    for table, columns in COMMAND_COLUMNS.items():
        op.execute(f"GRANT SELECT ({columns}) ON public.{table} TO rh_command")
    op.execute("GRANT EXECUTE ON FUNCTION rh_private.project_access(bigint, text) TO rh_command")
    op.execute(INSERT_GUARD)
    for signature in GUARD_SIGNATURES:
        op.execute(f"REVOKE EXECUTE ON FUNCTION rh_private.{signature} FROM PUBLIC")
        op.execute(f"ALTER FUNCTION rh_private.{signature} OWNER TO rh_owner")
    op.execute("""
        CREATE TRIGGER rh010_validate_audit BEFORE INSERT ON public.audit_logs
        FOR EACH ROW EXECUTE FUNCTION rh_private.guard_audit_insert()
    """)
    op.execute("""
        CREATE TRIGGER rh010_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON public.audit_logs
        FOR EACH STATEMENT EXECUTE FUNCTION rh_private.reject_audit_mutation()
    """)
    op.execute(f"GRANT SELECT ({METADATA}) ON public.audit_logs TO rh_report")
    op.execute("""
        CREATE POLICY rh_report_audit_read ON public.audit_logs FOR SELECT TO rh_report
        USING (rh_private.has_role('admin'))
    """)
    op.execute(f"""
        CREATE VIEW public.v_audit_events WITH (security_barrier = true) AS
        SELECT {METADATA} FROM public.audit_logs
    """)
    op.execute("ALTER VIEW public.v_audit_events OWNER TO rh_report")
    op.execute("REVOKE ALL ON public.v_audit_events FROM PUBLIC")
    op.execute("GRANT SELECT ON public.v_audit_events TO rh_app")


def downgrade() -> None:
    op.execute("DROP VIEW public.v_audit_events")
    op.execute("DROP POLICY rh_report_audit_read ON public.audit_logs")
    op.execute(f"REVOKE SELECT ({METADATA}) ON public.audit_logs FROM rh_report")
    op.execute("DROP TRIGGER rh010_append_only ON public.audit_logs")
    op.execute("DROP TRIGGER rh010_validate_audit ON public.audit_logs")
    for signature in reversed((*VALIDATOR_SIGNATURES, *GUARD_SIGNATURES)):
        op.execute(f"DROP FUNCTION rh_private.{signature}")
    op.execute("REVOKE EXECUTE ON FUNCTION rh_private.project_access(bigint, text) FROM rh_command")
    for table, columns in COMMAND_COLUMNS.items():
        op.execute(f"REVOKE SELECT ({columns}) ON public.{table} FROM rh_command")
