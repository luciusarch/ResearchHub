"""Add versioned, leader-scoped commands for research resources."""

import sqlalchemy as sa
from alembic import op

revision = "0027_library_resource_commands"
down_revision = "0026_team_builder_context"
branch_labels = None
depends_on = None

ACTIONS = "('research_resource_created', 'research_resource_edited')"
SCOPE = "rh_private.library_active_leader(project_id)"
RESOURCE_COLUMNS = "id, project_id, doi, created_by, edit_version"
MUTABLE_COLUMNS = "title, url, notes"
INSERT_COLUMNS = f"project_id, created_by, doi, {MUTABLE_COLUMNS}"
CREATE = "public.sp_create_research_resource(bigint, text, text, text, text)"
EDIT = "public.sp_edit_research_resource(bigint, bigint, bigint, text, text, text)"
ACTIVE_LEADER = "rh_private.library_active_leader(bigint)"
LOCK_PROJECT = "rh_private.library_lock_project(bigint)"
VALIDATE = "rh_private.library_validate_resource(text, text, text)"
VERSION_GUARD = "rh_private.library_resource_version()"
AUDIT_GUARD = "rh_private.library_validate_audit()"

HELPERS = r"""
CREATE FUNCTION rh_private.library_active_leader(target_project bigint) RETURNS boolean
LANGUAGE sql STABLE STRICT SECURITY INVOKER
SET search_path = pg_catalog, pg_temp SET row_security = on
RETURN rh_private.member_of(target_project, true)
    AND EXISTS (SELECT FROM public.projects p WHERE p.id = target_project AND p.status = 'active');

CREATE FUNCTION rh_private.library_lock_project(target_project bigint) RETURNS bigint
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
DECLARE
    actor bigint := public.rh006_actor_id();
BEGIN
    -- Reuse the team lock order and recheck leadership and account state after waiting.
    PERFORM public.rh006_lock_led_project(target_project, actor);
    IF rh_private.library_active_leader(target_project) IS DISTINCT FROM true THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Project scope is not accessible';
    END IF;
    RETURN actor;
END
$body$;

CREATE FUNCTION rh_private.library_validate_resource(resource_title text, doi text, url text)
RETURNS void LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp
AS $body$
DECLARE
    authority text[];
BEGIN
    IF resource_title IS NULL OR resource_title !~ '[^[:space:]]' THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'A resource title is required';
    END IF;
    IF (doi IS NULL AND url IS NULL)
       OR (doi IS NOT NULL AND (btrim(doi) = '' OR doi ~ U&'[\0001-\001f\007f-\009f]'))
    THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Invalid research resource locator';
    END IF;
    IF url IS NOT NULL THEN
        -- Match only literal HTTP(S) authorities. Encoded delimiters, userinfo and
        -- backslashes are excluded, including browser-normalized URL variants.
        authority := regexp_match(url COLLATE "C",
            '^https?://(\[[0-9a-f:.]+\]|[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.?)(?::([0-9]{1,5}))?(?:[/?#].*)?$',
            'i');
        IF authority IS NULL OR url ~ U&'[\0001-\0020\007f-\009f]'
           OR url ~ '[[:space:]]' OR strpos(url, chr(92)) > 0
           OR url COLLATE "C" ~* '%(0[0-9a-f]|1[0-9a-f]|7f)'
           OR (authority[2] IS NOT NULL AND authority[2]::integer NOT BETWEEN 1 AND 65535)
           OR (left(authority[1], 1) = '['
               AND (strpos(authority[1], ':') = 0 OR NOT pg_input_is_valid(
                        substr(authority[1], 2, length(authority[1]) - 2), 'inet')))
        THEN
            RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Invalid research resource URL';
        END IF;
    END IF;
END
$body$;

CREATE FUNCTION rh_private.library_resource_version() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp
AS $body$
BEGIN
    IF TG_OP = 'INSERT' THEN
        NEW.edit_version := 1;
    ELSE
        IF ROW(NEW.id, NEW.project_id, NEW.created_by, NEW.doi)
           IS DISTINCT FROM ROW(OLD.id, OLD.project_id, OLD.created_by, OLD.doi)
        THEN
            RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh020_resource_identity',
                MESSAGE = 'Research resource identity is immutable';
        END IF;
        NEW.edit_version := OLD.edit_version + 1;
    END IF;
    RETURN NEW;
END
$body$;
"""

COMMANDS = """
CREATE PROCEDURE public.sp_create_research_resource(
    IN target_project bigint, IN resource_title text, IN resource_doi text,
    IN resource_url text, IN resource_notes text, OUT resource_id bigint, OUT edit_version bigint
)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
DECLARE
    actor bigint := rh_private.library_lock_project(target_project);
BEGIN
    PERFORM rh_private.library_validate_resource(resource_title, resource_doi, resource_url);
    INSERT INTO public.research_resources AS r (project_id, created_by, title, doi, url, notes)
    VALUES (target_project, actor, resource_title, resource_doi, resource_url, resource_notes)
    RETURNING r.id, r.edit_version INTO resource_id, edit_version;

    INSERT INTO public.audit_logs (actor_id, action, entity_type, entity_id, occurred_at, new_data)
    VALUES (actor, 'research_resource_created', 'research_resource', resource_id, clock_timestamp(),
            jsonb_build_object('project_id', target_project, 'edit_version', edit_version));
END
$body$;

CREATE PROCEDURE public.sp_edit_research_resource(
    IN target_project bigint, IN resource_id bigint, IN expected_version bigint,
    IN resource_title text, IN resource_url text, IN resource_notes text, OUT edit_version bigint
)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
DECLARE
    actor bigint := rh_private.library_lock_project(target_project);
    stored_doi text;
    stored_version bigint;
BEGIN
    SELECT r.doi, r.edit_version INTO stored_doi, stored_version
    FROM public.research_resources r
    WHERE r.project_id = target_project AND r.id = resource_id
    FOR NO KEY UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Research resource scope is not accessible';
    END IF;
    IF expected_version IS NULL OR expected_version <= 0 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'A positive resource edit version is required';
    END IF;
    IF expected_version <> stored_version THEN
        RAISE EXCEPTION USING ERRCODE = 'P2001', CONSTRAINT = 'rh020_stale_resource',
            MESSAGE = 'Research resource version is stale';
    END IF;

    PERFORM rh_private.library_validate_resource(resource_title, stored_doi, resource_url);
    UPDATE public.research_resources AS r
    SET title = resource_title, url = resource_url, notes = resource_notes
    WHERE r.project_id = target_project AND r.id = resource_id
    RETURNING r.edit_version INTO edit_version;

    INSERT INTO public.audit_logs (actor_id, action, entity_type, entity_id, occurred_at, new_data)
    VALUES (actor, 'research_resource_edited', 'research_resource', resource_id, clock_timestamp(),
            jsonb_build_object('project_id', target_project, 'edit_version', edit_version));
END
$body$;
"""

AUDIT = """
CREATE FUNCTION rh_private.library_validate_audit() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp SET row_security = on
AS $body$
BEGIN
    IF current_user <> 'rh_command'
       OR (NEW.actor_id = rh_private.actor_id()) IS DISTINCT FROM true
    THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'Audit insertion requires the authorized command actor';
    END IF;
    IF NEW.entity_type IS DISTINCT FROM 'research_resource' OR NEW.old_data IS NOT NULL
       OR NEW.occurred_at IS NULL OR NOT isfinite(NEW.occurred_at)
       OR NEW.occurred_at < statement_timestamp() OR NEW.occurred_at > clock_timestamp()
       OR NOT EXISTS (
           SELECT FROM public.research_resources r
           WHERE r.id = NEW.entity_id
             AND NEW.new_data = jsonb_build_object('project_id', r.project_id, 'edit_version', r.edit_version)
             AND CASE NEW.action
                 WHEN 'research_resource_created' THEN r.edit_version = 1 AND r.created_by = NEW.actor_id
                 WHEN 'research_resource_edited' THEN r.edit_version > 1
                 ELSE false
             END
       )
    THEN
        RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = 'rh020_resource_audit',
            MESSAGE = 'Audit event does not match the research resource command';
    END IF;
    RETURN NEW;
END
$body$;
"""


def restore_business_audit_trigger(condition=""):
    op.execute(f"""
        CREATE TRIGGER rh010_validate_audit BEFORE INSERT ON public.audit_logs
        FOR EACH ROW {condition} EXECUTE FUNCTION rh_private.guard_audit_insert()
    """)


def upgrade():
    op.add_column("research_resources", sa.Column(
        "edit_version", sa.BigInteger(), nullable=False, server_default=sa.text("1"),
    ), schema="public")
    op.execute(HELPERS)
    op.execute(AUDIT)
    for function in (ACTIVE_LEADER, LOCK_PROJECT, VALIDATE, VERSION_GUARD, AUDIT_GUARD):
        op.execute(f"ALTER FUNCTION {function} OWNER TO rh_owner")
        op.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {ACTIVE_LEADER}, {LOCK_PROJECT}, {VALIDATE} TO rh_command")

    op.execute(f"GRANT SELECT ({RESOURCE_COLUMNS}) ON public.research_resources TO rh_command")
    op.execute(f"GRANT INSERT ({INSERT_COLUMNS}) ON public.research_resources TO rh_command")
    op.execute(f"GRANT UPDATE ({MUTABLE_COLUMNS}) ON public.research_resources TO rh_command")
    op.execute(f"""
        CREATE POLICY rh020_resource_read ON public.research_resources
            FOR SELECT TO rh_command USING ({SCOPE});
        CREATE POLICY rh020_resource_insert ON public.research_resources
            FOR INSERT TO rh_command WITH CHECK ({SCOPE} AND created_by = rh_private.actor_id());
        CREATE POLICY rh020_resource_update ON public.research_resources
            FOR UPDATE TO rh_command USING ({SCOPE}) WITH CHECK ({SCOPE});
        CREATE TRIGGER rh020_resource_version BEFORE INSERT OR UPDATE ON public.research_resources
            FOR EACH ROW EXECUTE FUNCTION rh_private.library_resource_version();
    """)
    op.execute(f"""
        CREATE POLICY rh020_resource_audit ON public.audit_logs
            FOR INSERT TO rh_command WITH CHECK (actor_id = rh_private.actor_id() AND action IN {ACTIONS})
    """)
    op.execute("DROP TRIGGER rh010_validate_audit ON public.audit_logs")
    restore_business_audit_trigger(f"WHEN (NEW.action NOT IN {ACTIONS})")
    op.execute(f"""
        CREATE TRIGGER rh020_validate_resource_audit BEFORE INSERT ON public.audit_logs
        FOR EACH ROW WHEN (NEW.action IN {ACTIONS}) EXECUTE FUNCTION rh_private.library_validate_audit()
    """)

    op.execute(COMMANDS)
    for procedure in (CREATE, EDIT):
        op.execute(f"ALTER PROCEDURE {procedure} OWNER TO rh_command")
        op.execute(f"REVOKE ALL ON PROCEDURE {procedure} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON PROCEDURE {procedure} TO rh_app")


def downgrade():
    op.execute("DROP TRIGGER rh020_validate_resource_audit ON public.audit_logs")
    op.execute(f"""
        DO $guard$ BEGIN
            IF EXISTS (SELECT FROM public.audit_logs WHERE action IN {ACTIONS}) THEN
                RAISE EXCEPTION 'Research resource audit history requires the forward schema';
            END IF;
        END $guard$
    """)
    op.execute("DROP TRIGGER rh010_validate_audit ON public.audit_logs")
    restore_business_audit_trigger()
    op.execute("DROP POLICY rh020_resource_audit ON public.audit_logs")
    for procedure in (EDIT, CREATE):
        op.execute(f"DROP PROCEDURE {procedure}")
    op.execute("DROP TRIGGER rh020_resource_version ON public.research_resources")
    for policy in ("rh020_resource_update", "rh020_resource_insert", "rh020_resource_read"):
        op.execute(f"DROP POLICY {policy} ON public.research_resources")
    op.execute(f"REVOKE UPDATE ({MUTABLE_COLUMNS}) ON public.research_resources FROM rh_command")
    op.execute(f"REVOKE INSERT ({INSERT_COLUMNS}) ON public.research_resources FROM rh_command")
    op.execute(f"REVOKE SELECT ({RESOURCE_COLUMNS}) ON public.research_resources FROM rh_command")
    for function in (AUDIT_GUARD, VERSION_GUARD, VALIDATE, LOCK_PROJECT, ACTIVE_LEADER):
        op.execute(f"DROP FUNCTION {function}")
    op.drop_column("research_resources", "edit_version", schema="public")
