"""Add versioned mentor commands and a completed-feedback projection."""

import sqlalchemy as sa
from alembic import op

revision = "0028_mentor_session_commands"
down_revision = "0027_library_resource_commands"
branch_labels = None
depends_on = None

RESOURCE_ACTIONS = "'research_resource_created', 'research_resource_edited'"
MENTOR_ACTIONS = (
    "'mentor_session_scheduled', 'mentor_session_rescheduled', "
    "'mentor_session_completed', 'mentor_session_cancelled'"
)
SCOPE = "advisor_id = rh_private.actor_id() AND rh_private.advisor_of(project_id)"
WORK_COMPLETED = "status = 'completed' AND rh_private.project_access(project_id, 'work')"
COMMAND_READ = "id, session_version, changed_at"
COMMAND_INSERT = "project_id, advisor_id, scheduled_at, status"
COMMAND_UPDATE = "scheduled_at, status, feedback"
PROJECTION_READ = "id, feedback"
SCHEDULE = "public.sp_schedule_mentor_session(bigint, timestamptz)"
PROJECTION = "public.fn_completed_mentor_feedback(bigint)"
HELPER_SIGNATURES = (
    "rh_private.mentor_lock_project(bigint)",
    "rh_private.mentor_lock_scheduled(bigint, bigint, bigint)",
    "rh_private.mentor_validate_time(timestamptz)",
    "rh_private.mentor_audit(bigint, bigint, text)",
)
TRIGGERS = ("rh_private.mentor_session_version()", "rh_private.mentor_validate_audit()")

HELPERS = """
CREATE FUNCTION rh_private.mentor_lock_project(target_project bigint) RETURNS bigint
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
DECLARE
    actor bigint := public.rh006_actor_id();
BEGIN
    IF rh_private.advisor_of(target_project) IS DISTINCT FROM true THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Mentor project scope is not accessible';
    END IF;

    -- Assignment writes take the same project lock in the existing RH-004 trigger.
    PERFORM public.rh004_lock_work_project(target_project, 'fk_mentor_sessions_project_id_advisor_id_project_advisors');
    PERFORM public.rh006_actor_id(true);
    IF NOT public.rh006_has_role(actor, ARRAY['advisor'], true)
       OR rh_private.advisor_of(target_project) IS DISTINCT FROM true
    THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Mentor project scope is not accessible';
    END IF;
    RETURN actor;
END
$body$;

CREATE FUNCTION rh_private.mentor_lock_scheduled(target_project bigint, target_session bigint, expected_version bigint)
RETURNS bigint LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
DECLARE
    actor bigint := rh_private.mentor_lock_project(target_project);
    existing_version bigint;
    existing_status text;
BEGIN
    -- Every session write already takes the project lock in RH-004.
    SELECT s.session_version, s.status INTO existing_version, existing_status
    FROM public.mentor_sessions s
    WHERE s.project_id = target_project AND s.id = target_session AND s.advisor_id = actor;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Mentor session scope is not accessible';
    END IF;
    IF expected_version IS NULL OR expected_version <= 0 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'A positive mentor session version is required';
    END IF;
    IF expected_version <> existing_version THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh020_stale_mentor_session',
            MESSAGE = 'Mentor session version is stale';
    END IF;
    IF existing_status <> 'scheduled' THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'ri_mentor_sessions_transition',
            MESSAGE = 'Only scheduled mentor sessions can be changed';
    END IF;
    RETURN actor;
END
$body$;

CREATE FUNCTION rh_private.mentor_validate_time(new_time timestamptz) RETURNS void
LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path = pg_catalog, pg_temp
AS $body$
BEGIN
    IF new_time IS NULL OR NOT isfinite(new_time) THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'A finite mentor session timestamp is required';
    END IF;
END
$body$;

CREATE FUNCTION rh_private.mentor_session_version() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp
AS $body$
BEGIN
    NEW.session_version := CASE WHEN TG_OP = 'INSERT' THEN 1 ELSE OLD.session_version + 1 END;
    NEW.changed_at := clock_timestamp();
    RETURN NEW;
END
$body$;

CREATE FUNCTION rh_private.mentor_audit(actor bigint, target_session bigint, event_action text) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
BEGIN
    INSERT INTO public.audit_logs (actor_id, action, entity_type, entity_id, occurred_at, new_data)
    SELECT actor, event_action, 'mentor_session', s.id, s.changed_at,
           jsonb_build_object('project_id', s.project_id, 'status', s.status, 'session_version', s.session_version)
    FROM public.mentor_sessions s WHERE s.id = target_session;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = 'rh020_mentor_audit',
            MESSAGE = 'Mentor session audit requires a session record';
    END IF;
END
$body$;
"""

SCHEDULE_SQL = """
CREATE PROCEDURE public.sp_schedule_mentor_session(
    IN target_project bigint, IN new_time timestamptz, OUT session_id bigint, OUT session_version bigint
)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
DECLARE
    actor bigint := rh_private.mentor_lock_project(target_project);
BEGIN
    PERFORM rh_private.mentor_validate_time(new_time);
    INSERT INTO public.mentor_sessions AS s (project_id, advisor_id, scheduled_at, status)
    VALUES (target_project, actor, new_time, 'scheduled')
    RETURNING s.id, s.session_version INTO session_id, session_version;
    PERFORM rh_private.mentor_audit(actor, session_id, 'mentor_session_scheduled');
END
$body$;
"""

UPDATES = (
    ("reschedule", "new_time timestamptz", "scheduled_at = new_time",
     "PERFORM rh_private.mentor_validate_time(new_time);", "mentor_session_rescheduled"),
    ("complete", "new_feedback text", "status = 'completed', feedback = new_feedback", """
        IF char_length(new_feedback) > 4000 THEN
            RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Mentor feedback exceeds 4000 characters';
        END IF;
     """, "mentor_session_completed"),
    ("cancel", "", "status = 'cancelled'", "", "mentor_session_cancelled"),
)


def update_signature(verb, extra):
    extra_type = f", {extra.split()[1]}" if extra else ""
    return f"public.sp_{verb}_mentor_session(bigint, bigint, bigint{extra_type})"


def create_update_procedure(verb, extra, assignments, validation, action):
    extra_arg = f", IN {extra}" if extra else ""
    op.execute(f"""
        CREATE PROCEDURE public.sp_{verb}_mentor_session(
            IN target_project bigint, IN target_session bigint, IN expected_version bigint{extra_arg},
            OUT session_version bigint
        )
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on
        AS $body$
        DECLARE
            actor bigint := rh_private.mentor_lock_scheduled(target_project, target_session, expected_version);
        BEGIN
            {validation}
            UPDATE public.mentor_sessions AS s
            SET {assignments}
            WHERE s.id = target_session AND s.project_id = target_project AND s.advisor_id = actor
              AND s.status = 'scheduled' AND s.session_version = expected_version
            RETURNING s.session_version INTO STRICT session_version;
            PERFORM rh_private.mentor_audit(actor, target_session, '{action}');
        END
        $body$;
    """)


AUDIT = """
CREATE FUNCTION rh_private.mentor_validate_audit() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
BEGIN
    IF current_user <> 'rh_command'
       OR (NEW.actor_id = rh_private.actor_id()) IS DISTINCT FROM true
    THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Audit insertion requires the authorized command actor';
    END IF;
    IF NEW.entity_type IS DISTINCT FROM 'mentor_session' OR NEW.old_data IS NOT NULL
       OR NEW.occurred_at IS NULL OR NOT isfinite(NEW.occurred_at)
       OR NEW.occurred_at < statement_timestamp() OR NEW.occurred_at > clock_timestamp()
       OR NOT EXISTS (
           SELECT FROM public.mentor_sessions s
           WHERE s.id = NEW.entity_id AND s.advisor_id = NEW.actor_id
             AND rh_private.advisor_of(s.project_id)
             AND s.changed_at = NEW.occurred_at
             AND NEW.new_data = jsonb_build_object(
                 'project_id', s.project_id, 'status', s.status, 'session_version', s.session_version)
             AND CASE NEW.action
                 WHEN 'mentor_session_scheduled' THEN s.status = 'scheduled' AND s.session_version = 1
                 WHEN 'mentor_session_rescheduled' THEN s.status = 'scheduled' AND s.session_version > 1
                 WHEN 'mentor_session_completed' THEN s.status = 'completed' AND s.session_version > 1
                 WHEN 'mentor_session_cancelled' THEN s.status = 'cancelled' AND s.session_version > 1
                 ELSE false
             END
       )
    THEN
        RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = 'rh020_mentor_audit',
            MESSAGE = 'Audit event does not match the mentor session command';
    END IF;
    RETURN NEW;
END
$body$;
"""

PROJECTION_SQL = """
CREATE FUNCTION public.fn_completed_mentor_feedback(target_project bigint)
RETURNS TABLE (session_id bigint, scheduled_at timestamptz, feedback text)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
BEGIN
    IF rh_private.project_access(target_project, 'work') IS DISTINCT FROM true THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Mentor project scope is not accessible';
    END IF;
    RETURN QUERY
        SELECT s.id, s.scheduled_at, s.feedback FROM public.mentor_sessions s
        WHERE s.project_id = target_project AND s.status = 'completed'
        ORDER BY s.scheduled_at, s.id;
END
$body$;
"""


def replace_business_dispatch(excluded_actions):
    op.execute("DROP TRIGGER rh010_validate_audit ON public.audit_logs")
    op.execute(f"""
        CREATE TRIGGER rh010_validate_audit BEFORE INSERT ON public.audit_logs
        FOR EACH ROW WHEN (NEW.action NOT IN ({excluded_actions})) EXECUTE FUNCTION rh_private.guard_audit_insert()
    """)


def upgrade():
    op.add_column("mentor_sessions", sa.Column(
        "session_version", sa.BigInteger(), nullable=False, server_default=sa.text("1"),
    ), schema="public")
    op.add_column("mentor_sessions", sa.Column("changed_at", sa.DateTime(timezone=True)), schema="public")
    op.execute(HELPERS)
    op.execute(AUDIT)
    for function in (*HELPER_SIGNATURES, *TRIGGERS):
        op.execute(f"ALTER FUNCTION {function} OWNER TO rh_owner")
        op.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {', '.join(HELPER_SIGNATURES)}, rh_private.advisor_of(bigint) TO rh_command")
    # Keep the existing integrity trigger running as the RLS-bound command caller.
    op.execute("ALTER FUNCTION public.rh004_guard_mentor_session() SET row_security = on")

    for privilege, columns in (
        ("SELECT", COMMAND_READ), ("INSERT", COMMAND_INSERT), ("UPDATE", COMMAND_UPDATE),
    ):
        op.execute(f"GRANT {privilege} ({columns}) ON public.mentor_sessions TO rh_command")
    op.execute("GRANT SELECT (session_version) ON public.mentor_sessions TO rh_app")
    op.execute(f"""
        CREATE POLICY rh020_mentor_insert ON public.mentor_sessions FOR INSERT TO rh_command
            WITH CHECK ({SCOPE} AND status = 'scheduled');
        CREATE POLICY rh020_mentor_update ON public.mentor_sessions FOR UPDATE TO rh_command
            USING ({SCOPE} AND status = 'scheduled') WITH CHECK ({SCOPE});
        CREATE TRIGGER rh020_mentor_session_version BEFORE INSERT OR UPDATE ON public.mentor_sessions
            FOR EACH ROW EXECUTE FUNCTION rh_private.mentor_session_version();
        CREATE POLICY rh020_mentor_audit ON public.audit_logs FOR INSERT TO rh_command
            WITH CHECK (actor_id = rh_private.actor_id() AND action IN ({MENTOR_ACTIONS}));
    """)
    replace_business_dispatch(f"{RESOURCE_ACTIONS}, {MENTOR_ACTIONS}")
    op.execute(f"""
        CREATE TRIGGER rh020_validate_mentor_audit BEFORE INSERT ON public.audit_logs
        FOR EACH ROW WHEN (NEW.action IN ({MENTOR_ACTIONS})) EXECUTE FUNCTION rh_private.mentor_validate_audit()
    """)

    op.execute(SCHEDULE_SQL)
    for update in UPDATES:
        create_update_procedure(*update)
    for procedure in (SCHEDULE, *(update_signature(verb, extra) for verb, extra, *_ in UPDATES)):
        op.execute(f"ALTER PROCEDURE {procedure} OWNER TO rh_command")
        op.execute(f"REVOKE ALL ON PROCEDURE {procedure} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON PROCEDURE {procedure} TO rh_app")

    op.execute(f"GRANT SELECT ({PROJECTION_READ}) ON public.mentor_sessions TO rh_report")
    op.execute(f"""
        CREATE POLICY rh020_mentor_completed_feedback ON public.mentor_sessions FOR SELECT TO rh_report
            USING ({WORK_COMPLETED})
    """)
    op.execute(PROJECTION_SQL)
    op.execute(f"ALTER FUNCTION {PROJECTION} OWNER TO rh_report")
    op.execute(f"REVOKE ALL ON FUNCTION {PROJECTION} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {PROJECTION} TO rh_app")


def downgrade():
    op.execute("LOCK TABLE public.mentor_sessions, public.audit_logs IN ACCESS EXCLUSIVE MODE")
    op.execute(f"""
        DO $guard$ BEGIN
            IF EXISTS (SELECT FROM public.audit_logs WHERE action IN ({MENTOR_ACTIONS})) THEN
                RAISE EXCEPTION 'Mentor session audit history requires the forward schema';
            END IF;
        END $guard$
    """)
    op.execute(f"DROP FUNCTION {PROJECTION}")
    op.execute("DROP POLICY rh020_mentor_completed_feedback ON public.mentor_sessions")
    op.execute(f"REVOKE SELECT ({PROJECTION_READ}) ON public.mentor_sessions FROM rh_report")
    for procedure in (SCHEDULE, *(update_signature(verb, extra) for verb, extra, *_ in UPDATES)):
        op.execute(f"DROP PROCEDURE {procedure}")
    op.execute("DROP TRIGGER rh020_validate_mentor_audit ON public.audit_logs")
    replace_business_dispatch(RESOURCE_ACTIONS)
    op.execute("DROP POLICY rh020_mentor_audit ON public.audit_logs")
    op.execute("DROP TRIGGER rh020_mentor_session_version ON public.mentor_sessions")
    op.execute("REVOKE SELECT (session_version) ON public.mentor_sessions FROM rh_app")
    for policy in ("rh020_mentor_update", "rh020_mentor_insert"):
        op.execute(f"DROP POLICY {policy} ON public.mentor_sessions")
    for privilege, columns in (
        ("UPDATE", COMMAND_UPDATE), ("INSERT", COMMAND_INSERT), ("SELECT", COMMAND_READ),
    ):
        op.execute(f"REVOKE {privilege} ({columns}) ON public.mentor_sessions FROM rh_command")
    op.execute("REVOKE EXECUTE ON FUNCTION rh_private.advisor_of(bigint) FROM rh_command")
    op.execute("ALTER FUNCTION public.rh004_guard_mentor_session() SET row_security = off")
    for function in (*TRIGGERS, *reversed(HELPER_SIGNATURES)):
        op.execute(f"DROP FUNCTION {function}")
    op.drop_column("mentor_sessions", "changed_at", schema="public")
    op.drop_column("mentor_sessions", "session_version", schema="public")
