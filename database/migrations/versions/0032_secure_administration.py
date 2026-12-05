"""Add narrow, audited account administration and credential rotation commands."""

from pathlib import Path
from runpy import run_path

from alembic import op

revision = "0032_secure_administration"
down_revision = "0031_observatory_revision_read"
branch_labels = None
depends_on = None

ACTIONS = "'user_role_assigned','user_role_revoked','user_account_status_changed','password_changed'"
ROLE_CODES = "'admin','student','advisor','coordinator','evaluator','auditor'"
PROTECTED = "SET search_path = pg_catalog, pg_temp SET row_security = on"
SIGNATURES = (
    ("FUNCTION", "public.fn_admin_accounts()", "rh_command"),
    ("PROCEDURE", "public.sp_admin_set_role(bigint,text,boolean)", "rh_command"),
    ("PROCEDURE", "public.sp_admin_set_account_status(bigint,boolean,boolean)", "rh_command"),
    ("PROCEDURE", "public.sp_change_own_password(text,text)", "rh_credential_owner"),
)

READ = f"""
CREATE FUNCTION public.fn_admin_accounts()
RETURNS TABLE (id bigint, display_name text, is_active boolean, created_at timestamptz, roles text[])
LANGUAGE plpgsql STABLE SECURITY DEFINER {PROTECTED}
AS $body$
BEGIN
    IF NOT rh_private.has_role('admin') THEN
        RAISE EXCEPTION USING ERRCODE='42501', MESSAGE='Administration requires an active admin';
    END IF;
    RETURN QUERY SELECT u.id, u.display_name, u.is_active, u.created_at,
        ARRAY(SELECT r.code FROM public.user_roles ur JOIN public.roles r ON r.id=ur.role_id
              WHERE ur.user_id=u.id ORDER BY r.code)
        FROM public.users u;
END
$body$;
"""

GUARDS = f"""
CREATE FUNCTION rh_private.admin_lock_target(target bigint) RETURNS bigint
LANGUAGE plpgsql SECURITY INVOKER {PROTECTED}
AS $body$
DECLARE actor bigint;
BEGIN
    PERFORM public.rh004_require_read_committed();
    -- Serialize administrative writes before any user lock or authorization decision.
    PERFORM pg_advisory_xact_lock(23023, 1);
    actor := rh_private.actor_id();
    IF NOT rh_private.has_role('admin') THEN
        RAISE EXCEPTION USING ERRCODE='42501', MESSAGE='Administration requires an active admin';
    END IF;
    PERFORM 1 FROM public.users WHERE id=target FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002', MESSAGE='Account not found'; END IF;
    RETURN actor;
END
$body$;

CREATE FUNCTION rh_private.admin_check_removal(target bigint, removed text) RETURNS void
LANGUAGE plpgsql SECURITY INVOKER {PROTECTED}
AS $body$
BEGIN
    IF (removed IS NULL OR removed='admin')
       AND EXISTS (SELECT FROM public.users u JOIN public.user_roles ur ON ur.user_id=u.id
                   JOIN public.roles r ON r.id=ur.role_id WHERE u.id=target AND u.is_active AND r.code='admin')
       AND NOT EXISTS (SELECT FROM public.users u JOIN public.user_roles ur ON ur.user_id=u.id
                       JOIN public.roles r ON r.id=ur.role_id WHERE u.id<>target AND u.is_active AND r.code='admin')
    THEN RAISE EXCEPTION USING ERRCODE='P2001', MESSAGE='An active admin must remain'; END IF;
    IF ((removed IS NULL OR removed='student')
         AND EXISTS (SELECT FROM public.project_members m JOIN public.projects p ON p.id=m.project_id
                     WHERE m.user_id=target AND m.ended_at IS NULL AND p.status IN ('planning','active')
                       AND (removed IS NULL OR m.member_role='leader')))
       OR ((removed IS NULL OR removed='advisor')
           AND EXISTS (SELECT FROM public.project_advisors WHERE advisor_id=target AND ended_at IS NULL))
       OR ((removed IS NULL OR removed='coordinator')
           AND EXISTS (SELECT FROM public.opportunities WHERE coordinator_id=target AND status IN ('draft','open')))
       OR ((removed IS NULL OR removed='evaluator')
           AND EXISTS (SELECT FROM public.application_evaluations WHERE evaluator_id=target AND published_at IS NULL))
    THEN RAISE EXCEPTION USING ERRCODE='P2001', MESSAGE='Resolve active work before changing access'; END IF;
END
$body$;
"""

COMMANDS = f"""
CREATE PROCEDURE public.sp_admin_set_role(target bigint, role_code text, assigned boolean)
LANGUAGE plpgsql SECURITY DEFINER {PROTECTED}
AS $body$
DECLARE actor bigint; role_key bigint; changed integer;
BEGIN
    actor := rh_private.admin_lock_target(target);
    IF role_code IS NULL OR role_code NOT IN ({ROLE_CODES}) OR assigned IS NULL THEN
        RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='Invalid role command';
    END IF;
    SELECT id INTO role_key FROM public.roles WHERE code=role_code;
    IF role_key IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002', MESSAGE='Role not found'; END IF;
    IF assigned THEN
        INSERT INTO public.user_roles(user_id,role_id) VALUES(target,role_key) ON CONFLICT DO NOTHING;
    ELSE
        IF actor=target AND role_code='admin' THEN
            RAISE EXCEPTION USING ERRCODE='P2001', MESSAGE='Self removal is prohibited';
        END IF;
        PERFORM rh_private.admin_check_removal(target,role_code);
        DELETE FROM public.user_roles WHERE user_id=target AND role_id=role_key;
    END IF;
    GET DIAGNOSTICS changed = ROW_COUNT;
    IF changed<>1 THEN RAISE EXCEPTION USING ERRCODE='P2001', MESSAGE='Role state conflict'; END IF;
    INSERT INTO public.audit_logs(actor_id,action,entity_type,entity_id,occurred_at,new_data)
    VALUES(actor,CASE WHEN assigned THEN 'user_role_assigned' ELSE 'user_role_revoked' END,
           'user',target,clock_timestamp(),jsonb_build_object('role',role_code));
END
$body$;

CREATE PROCEDURE public.sp_admin_set_account_status(target bigint, expected boolean, active boolean)
LANGUAGE plpgsql SECURITY DEFINER {PROTECTED}
AS $body$
DECLARE actor bigint;
BEGIN
    actor := rh_private.admin_lock_target(target);
    IF expected IS NULL OR active IS NULL OR expected=active OR (actor=target AND NOT active) THEN
        RAISE EXCEPTION USING ERRCODE='P2001', MESSAGE='Account state conflict';
    END IF;
    IF NOT active THEN PERFORM rh_private.admin_check_removal(target,NULL); END IF;
    UPDATE public.users SET is_active=active WHERE id=target AND is_active=expected;
    IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P2001', MESSAGE='Account state conflict'; END IF;
    INSERT INTO public.audit_logs(actor_id,action,entity_type,entity_id,occurred_at,old_data,new_data)
    VALUES(actor,'user_account_status_changed','user',target,clock_timestamp(),
           jsonb_build_object('is_active',expected),jsonb_build_object('is_active',active));
END
$body$;

CREATE PROCEDURE public.sp_change_own_password(previous_hash text, replacement_hash text)
LANGUAGE plpgsql SECURITY DEFINER {PROTECTED}
AS $body$
DECLARE actor bigint := rh_private.actor_id();
BEGIN
    IF actor IS NULL THEN RAISE EXCEPTION USING ERRCODE='42501', MESSAGE='Inactive actor'; END IF;
    IF previous_hash IS NULL OR replacement_hash IS NULL OR previous_hash=replacement_hash
       OR octet_length(previous_hash)>256 OR octet_length(replacement_hash)<>97
       OR split_part(replacement_hash,'$',2)<>'argon2id'
       OR split_part(replacement_hash,'$',3)<>'v=19'
       OR split_part(replacement_hash,'$',4)<>'m=65536,t=3,p=1'
       OR split_part(replacement_hash,'$',5) !~ '^[A-Za-z0-9+/]{{22}}$'
       OR split_part(replacement_hash,'$',6) !~ '^[A-Za-z0-9+/]{{43}}$'
    THEN RAISE EXCEPTION USING ERRCODE='22023', MESSAGE='Invalid credential replacement'; END IF;
    UPDATE public.users SET password_hash=replacement_hash
      WHERE id=actor AND is_active AND password_hash=previous_hash;
    IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P2001', MESSAGE='Credential state conflict'; END IF;
    INSERT INTO public.audit_logs(actor_id,action,entity_type,entity_id,occurred_at,new_data)
    VALUES(actor,'password_changed','user',actor,clock_timestamp(),'{{}}'::jsonb);
END
$body$;
"""

AUDIT = f"""
CREATE FUNCTION rh_private.admin_validate_audit() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER {PROTECTED}
AS $body$
DECLARE valid boolean := false;
BEGIN
    IF NEW.actor_id IS DISTINCT FROM rh_private.actor_id() OR NEW.actor_id IS NULL
       OR NEW.entity_type IS DISTINCT FROM 'user' OR NEW.entity_id IS NULL OR NEW.entity_id<=0
       OR NEW.occurred_at IS NULL OR NEW.occurred_at<statement_timestamp() OR NEW.occurred_at>clock_timestamp()
       OR coalesce(octet_length(NEW.old_data::text),0)+coalesce(octet_length(NEW.new_data::text),0)>512
    THEN RAISE EXCEPTION USING ERRCODE='23514', MESSAGE='Invalid administration audit'; END IF;
    IF NEW.action='password_changed' THEN
        valid := current_user='rh_credential_owner' AND NEW.actor_id=NEW.entity_id
                 AND NEW.old_data IS NULL AND NEW.new_data='{{}}'::jsonb;
    ELSIF current_user='rh_command' AND rh_private.has_role('admin') THEN
        IF NEW.action='user_account_status_changed' THEN
            SELECT NEW.old_data=jsonb_build_object('is_active',NOT u.is_active)
               AND NEW.new_data=jsonb_build_object('is_active',u.is_active)
            INTO valid FROM public.users u WHERE u.id=NEW.entity_id;
        ELSIF NEW.action IN ('user_role_assigned','user_role_revoked') THEN
            SELECT NEW.old_data IS NULL AND NEW.new_data=jsonb_build_object('role',r.code)
              AND (EXISTS (SELECT FROM public.user_roles ur WHERE ur.user_id=u.id AND ur.role_id=r.id))
                    = (NEW.action='user_role_assigned')
            INTO valid FROM public.roles r CROSS JOIN public.users u
            WHERE r.code=NEW.new_data->>'role' AND r.code IN ({ROLE_CODES}) AND u.id=NEW.entity_id;
        END IF;
    END IF;
    IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='23514', MESSAGE='Invalid administration audit'; END IF;
    RETURN NEW;
END
$body$;
"""


def business_dispatch(extra=""):
    prior = run_path(str(Path(__file__).with_name("0028_mentor_session_commands.py")))
    prior["replace_business_dispatch"](f"{prior['RESOURCE_ACTIONS']}, {prior['MENTOR_ACTIONS']}{extra}")


def upgrade():
    op.execute("GRANT SELECT (display_name,created_at), UPDATE (is_active) ON public.users TO rh_command")
    op.execute("GRANT SELECT (evaluator_id,published_at) ON public.application_evaluations TO rh_command")
    op.execute("GRANT INSERT (user_id,role_id), DELETE ON public.user_roles TO rh_command")
    op.execute("GRANT USAGE ON SCHEMA rh_private TO rh_credential_owner")
    op.execute("GRANT EXECUTE ON FUNCTION rh_private.actor_id() TO rh_credential_owner")
    op.execute("GRANT EXECUTE ON FUNCTION rh_private.has_role(text) TO rh_command")
    op.execute("GRANT UPDATE (password_hash) ON public.users TO rh_credential_owner")
    op.execute("GRANT INSERT (actor_id,action,entity_type,entity_id,occurred_at,new_data) ON public.audit_logs TO rh_credential_owner")
    op.execute("GRANT USAGE ON SEQUENCE public.audit_logs_id_seq TO rh_credential_owner")
    op.execute("""
        CREATE POLICY rh023_evaluations ON public.application_evaluations FOR SELECT TO rh_command
          USING (rh_private.has_role('admin'));
        CREATE POLICY rh023_state ON public.users FOR UPDATE TO rh_command
          USING (rh_private.has_role('admin')) WITH CHECK (rh_private.has_role('admin'));
        CREATE POLICY rh023_password ON public.users FOR UPDATE TO rh_credential_owner
          USING (id=rh_private.actor_id() AND is_active)
          WITH CHECK (id=rh_private.actor_id() AND is_active);
        CREATE POLICY rh023_role_insert ON public.user_roles FOR INSERT TO rh_command
          WITH CHECK (rh_private.has_role('admin'));
        CREATE POLICY rh023_role_delete ON public.user_roles FOR DELETE TO rh_command
          USING (rh_private.has_role('admin'));
        CREATE POLICY rh023_admin_audit ON public.audit_logs FOR INSERT TO rh_command
          WITH CHECK (actor_id=rh_private.actor_id() AND rh_private.has_role('admin')
                      AND action IN ('user_role_assigned','user_role_revoked','user_account_status_changed'));
        CREATE POLICY rh023_password_audit ON public.audit_logs FOR INSERT TO rh_credential_owner
          WITH CHECK (actor_id=rh_private.actor_id() AND entity_id=actor_id AND action='password_changed');
    """)
    op.execute(READ + GUARDS + COMMANDS + AUDIT)
    for sig in ("admin_lock_target(bigint)", "admin_check_removal(bigint,text)", "admin_validate_audit()"):
        op.execute(f"REVOKE ALL ON FUNCTION rh_private.{sig} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION rh_private.{sig} TO rh_command")
    op.execute("GRANT EXECUTE ON FUNCTION rh_private.admin_validate_audit() TO rh_credential_owner")
    for kind, signature, owner in SIGNATURES:
        op.execute(f"REVOKE ALL ON {kind} {signature} FROM PUBLIC")
        op.execute(f"ALTER {kind} {signature} OWNER TO {owner}")
        op.execute(f"GRANT EXECUTE ON {kind} {signature} TO rh_app")
    business_dispatch(f", {ACTIONS}")
    op.execute(f"""
        CREATE TRIGGER rh023_validate_audit BEFORE INSERT ON public.audit_logs
        FOR EACH ROW WHEN (NEW.action IN ({ACTIONS})) EXECUTE FUNCTION rh_private.admin_validate_audit()
    """)


def downgrade():
    op.execute(f"""
        LOCK TABLE public.audit_logs IN SHARE ROW EXCLUSIVE MODE;
        DO $$ BEGIN
          IF EXISTS (SELECT FROM public.audit_logs WHERE action IN ({ACTIONS})) THEN
            RAISE EXCEPTION 'Administration audit history requires the forward schema';
          END IF;
        END $$;
        DROP TRIGGER rh023_validate_audit ON public.audit_logs;
    """)
    business_dispatch()
    for kind, signature, _ in SIGNATURES:
        op.execute(f"DROP {kind} {signature}")
    op.execute("""
        DROP FUNCTION rh_private.admin_lock_target(bigint), rh_private.admin_check_removal(bigint,text),
          rh_private.admin_validate_audit();
        DROP POLICY rh023_evaluations ON public.application_evaluations;
        DROP POLICY rh023_state ON public.users;
        DROP POLICY rh023_password ON public.users;
        DROP POLICY rh023_role_insert ON public.user_roles;
        DROP POLICY rh023_role_delete ON public.user_roles;
        DROP POLICY rh023_admin_audit ON public.audit_logs;
        DROP POLICY rh023_password_audit ON public.audit_logs;
        REVOKE SELECT (display_name,created_at), UPDATE (is_active) ON public.users FROM rh_command;
        REVOKE SELECT (evaluator_id,published_at) ON public.application_evaluations FROM rh_command;
        REVOKE INSERT (user_id,role_id), DELETE ON public.user_roles FROM rh_command;
        REVOKE EXECUTE ON FUNCTION rh_private.has_role(text) FROM rh_command;
        REVOKE EXECUTE ON FUNCTION rh_private.actor_id() FROM rh_credential_owner;
        REVOKE USAGE ON SCHEMA rh_private FROM rh_credential_owner;
        REVOKE UPDATE (password_hash) ON public.users FROM rh_credential_owner;
        REVOKE INSERT (actor_id,action,entity_type,entity_id,occurred_at,new_data) ON public.audit_logs FROM rh_credential_owner;
        REVOKE USAGE ON SEQUENCE public.audit_logs_id_seq FROM rh_credential_owner;
    """)
