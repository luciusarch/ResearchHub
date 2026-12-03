"""Add explicit recommendation consent, append-only history and scope helpers."""

import sqlalchemy as sa
from alembic import op

revision = "0023_recommendation_consent"
down_revision = "0022_authentication_access"
branch_labels = None
depends_on = None

STATE = """
    (consent_granted_at IS NULL AND consent_withdrawn_at IS NULL AND consent_version IS NULL)
    OR (consent_granted_at IS NOT NULL AND isfinite(consent_granted_at)
        AND consent_version IS NOT NULL AND consent_version > 0
        AND (consent_withdrawn_at IS NULL OR
             (isfinite(consent_withdrawn_at) AND consent_withdrawn_at >= consent_granted_at)))
"""

PROFILE_COLUMNS = (
    "user_id, availability_hours, interest_category, experience_count, "
    "consent_granted_at, consent_withdrawn_at, consent_version"
)
WRITABLE_COLUMNS = PROFILE_COLUMNS.removeprefix("user_id, ")

READ_SCOPES = {
    "users": ("id, is_active", "is_active"),
    "roles": ("id, code", "code = 'student'"),
    "user_roles": ("user_id, role_id", "role_id IN (SELECT r.id FROM public.roles AS r WHERE r.code = 'student')"),
    "projects": ("id, opportunity_id, status, independent_team_limit",
                 "status = 'active' AND rh_private.member_of(id, true)"),
    "opportunities": ("id, max_team_size, category",
                      "EXISTS (SELECT FROM public.projects AS p WHERE p.opportunity_id = opportunities.id)"),
    "project_members": ("project_id, user_id, ended_at", "ended_at IS NULL"),
    "project_skills": ("project_id, skill_id, required_level, required_count",
                       "rh_private.member_of(project_id, true)"),
    "skills": ("id, label", "true"),
    "user_skills": ("user_id, skill_id, proficiency", "true"),
    "recommendation_profiles": (PROFILE_COLUMNS, """
        user_id = rh_private.actor_id() OR
        (consent_version = 1 AND consent_granted_at IS NOT NULL AND consent_withdrawn_at IS NULL)
    """),
}

PREFLIGHT = """
DO $roles$
BEGIN
    IF NOT EXISTS (
        SELECT FROM pg_catalog.pg_roles AS r
        WHERE r.rolname = 'rh_recommend'
          AND NOT (r.rolcanlogin OR r.rolsuper OR r.rolbypassrls OR r.rolinherit
                   OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication)
          AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members AS m
                          WHERE m.member = r.oid OR m.roleid = r.oid)
          AND NOT pg_catalog.has_database_privilege(r.oid, current_database(), 'CREATE')
    ) THEN
        RAISE EXCEPTION 'Provision the restricted recommendation role first';
    END IF;
END
$roles$;
"""

HISTORY = """
CREATE TABLE rh_private.recommendation_consent_events (
    id bigint GENERATED ALWAYS AS IDENTITY,
    user_id bigint NOT NULL,
    event_kind text NOT NULL,
    consent_version integer NOT NULL,
    occurred_at timestamptz NOT NULL,
    CONSTRAINT pk_recommendation_consent_events PRIMARY KEY (id),
    CONSTRAINT fk_recommendation_consent_events_users FOREIGN KEY (user_id)
        REFERENCES public.users(id) ON DELETE RESTRICT,
    CONSTRAINT ck_recommendation_consent_events_kind CHECK (event_kind IN ('granted', 'withdrawn')),
    CONSTRAINT ck_recommendation_consent_events_version CHECK (consent_version > 0),
    CONSTRAINT ck_recommendation_consent_events_time CHECK (pg_catalog.isfinite(occurred_at))
);
ALTER TABLE rh_private.recommendation_consent_events OWNER TO rh_owner;
ALTER TABLE rh_private.recommendation_consent_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE rh_private.recommendation_consent_events FORCE ROW LEVEL SECURITY;
REVOKE ALL ON rh_private.recommendation_consent_events FROM PUBLIC;
CREATE TRIGGER rh019_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON rh_private.recommendation_consent_events
FOR EACH STATEMENT EXECUTE FUNCTION rh_private.reject_audit_mutation();
GRANT INSERT (user_id, event_kind, consent_version, occurred_at)
    ON rh_private.recommendation_consent_events TO rh_recommend;
CREATE POLICY rh019_consent_event_insert ON rh_private.recommendation_consent_events
    FOR INSERT TO rh_recommend WITH CHECK (user_id = rh_private.actor_id());
"""

LIFECYCLE = """
CREATE FUNCTION rh_private.require_recommendation_student() RETURNS bigint
LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $student$
DECLARE
    actor bigint := rh_private.actor_id();
BEGIN
    PERFORM public.rh004_require_read_committed();
    IF actor IS NULL OR rh_private.has_role('student') IS DISTINCT FROM true THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'An active student is required';
    END IF;
    RETURN actor;
END
$student$;

CREATE FUNCTION rh_team.grant_recommendation_consent(version integer) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $grant$
DECLARE
    actor bigint := rh_private.require_recommendation_student();
    previous public.recommendation_profiles%ROWTYPE;
    changed_at timestamptz;
BEGIN
    IF version IS DISTINCT FROM 1 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'The current consent version is required';
    END IF;
    INSERT INTO public.recommendation_profiles (user_id) VALUES (actor) ON CONFLICT (user_id) DO NOTHING;
    SELECT p.* INTO STRICT previous FROM public.recommendation_profiles AS p
    WHERE p.user_id = actor FOR NO KEY UPDATE;
    IF previous.consent_version = version AND previous.consent_withdrawn_at IS NULL THEN
        RETURN false;
    END IF;
    changed_at := greatest(clock_timestamp(), previous.consent_granted_at, previous.consent_withdrawn_at);
    UPDATE public.recommendation_profiles AS p
    SET consent_granted_at = changed_at, consent_withdrawn_at = NULL, consent_version = version
    WHERE p.user_id = actor;
    INSERT INTO rh_private.recommendation_consent_events (user_id, event_kind, consent_version, occurred_at)
    VALUES (actor, 'granted', version, changed_at);
    RETURN true;
END
$grant$;

CREATE FUNCTION rh_team.update_recommendation_preferences(hours numeric, category text, experience integer) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $edit$
DECLARE
    actor bigint := rh_private.require_recommendation_student();
BEGIN
    INSERT INTO public.recommendation_profiles (user_id, availability_hours, interest_category, experience_count)
    VALUES (actor, hours, category, experience)
    ON CONFLICT (user_id) DO UPDATE SET
        availability_hours = excluded.availability_hours,
        interest_category = excluded.interest_category,
        experience_count = excluded.experience_count;
END
$edit$;

CREATE FUNCTION rh_team.withdraw_recommendation_consent() RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $withdraw$
DECLARE
    actor bigint := rh_private.require_recommendation_student();
    previous public.recommendation_profiles%ROWTYPE;
    changed_at timestamptz;
BEGIN
    SELECT p.* INTO previous FROM public.recommendation_profiles AS p
    WHERE p.user_id = actor FOR NO KEY UPDATE;
    IF previous.consent_granted_at IS NULL OR previous.consent_withdrawn_at IS NOT NULL THEN
        RETURN false;
    END IF;
    changed_at := greatest(clock_timestamp(), previous.consent_granted_at);
    UPDATE public.recommendation_profiles AS p SET consent_withdrawn_at = changed_at WHERE p.user_id = actor;
    INSERT INTO rh_private.recommendation_consent_events (user_id, event_kind, consent_version, occurred_at)
    VALUES (actor, 'withdrawn', previous.consent_version, changed_at);
    RETURN true;
END
$withdraw$;
"""

SCOPE = """
CREATE FUNCTION rh_private.recommendation_context(target_project bigint)
RETURNS TABLE (linked_category text)
LANGUAGE sql STABLE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $scope$
    SELECT o.category
    FROM public.projects AS p
    LEFT JOIN public.opportunities AS o ON o.id = p.opportunity_id
    WHERE p.id = target_project AND p.status = 'active'
        AND rh_private.has_role('student') AND rh_private.member_of(p.id, true)
        AND (SELECT count(*) FROM public.project_members AS m
             WHERE m.project_id = p.id AND m.ended_at IS NULL)
            < CASE WHEN p.opportunity_id IS NULL THEN p.independent_team_limit ELSE o.max_team_size END;
$scope$;

CREATE FUNCTION rh_private.eligible_recommendation_ids(target_project bigint, target_candidate bigint)
RETURNS TABLE (user_id bigint)
LANGUAGE sql STABLE SECURITY INVOKER
SET search_path = pg_catalog, pg_temp SET row_security = on
AS $scope$
    SELECT p.user_id
    FROM public.recommendation_profiles AS p
    JOIN public.users AS u ON u.id = p.user_id AND u.is_active
    WHERE EXISTS (SELECT FROM rh_private.recommendation_context(target_project))
        AND (target_candidate IS NULL OR p.user_id = target_candidate)
        AND p.user_id <> rh_private.actor_id()
        AND p.consent_version = 1 AND p.consent_granted_at IS NOT NULL AND p.consent_withdrawn_at IS NULL
        AND EXISTS (SELECT FROM public.user_roles AS ur JOIN public.roles AS r ON r.id = ur.role_id
                    WHERE ur.user_id = p.user_id AND r.code = 'student')
        AND NOT EXISTS (SELECT FROM public.project_members AS m
                        WHERE m.project_id = target_project AND m.user_id = p.user_id AND m.ended_at IS NULL)
        AND (SELECT count(*) FROM public.project_members AS m
             WHERE m.user_id = p.user_id AND m.ended_at IS NULL) < 3;
$scope$;
"""

ENTRY_POINTS = (
    "rh_team.grant_recommendation_consent(integer)",
    "rh_team.update_recommendation_preferences(numeric,text,integer)",
    "rh_team.withdraw_recommendation_consent()",
)
INTERNAL = (
    "rh_private.require_recommendation_student()",
    "rh_private.recommendation_context(bigint)",
    "rh_private.eligible_recommendation_ids(bigint,bigint)",
)
SHARED = ("rh_private.actor_id()", "rh_private.has_role(text)", "rh_private.member_of(bigint,boolean)",
          "public.rh004_require_read_committed()")
DOWNGRADE_GUARD = """
LOCK TABLE public.recommendation_profiles, rh_private.recommendation_consent_events IN ACCESS EXCLUSIVE MODE;
DO $preserve$
BEGIN
    IF EXISTS (SELECT FROM rh_private.recommendation_consent_events)
       OR EXISTS (SELECT FROM public.recommendation_profiles WHERE consent_granted_at IS NOT NULL) THEN
        RAISE EXCEPTION USING ERRCODE = '23514', CONSTRAINT = 'rh019_consent_history_retained',
            MESSAGE = 'Downgrade would remove retained consent history';
    END IF;
END
$preserve$;
"""


def upgrade():
    op.execute(PREFLIGHT)
    op.add_column("recommendation_profiles", sa.Column("consent_granted_at", sa.DateTime(timezone=True)))
    op.add_column("recommendation_profiles", sa.Column("consent_withdrawn_at", sa.DateTime(timezone=True)))
    op.add_column("recommendation_profiles", sa.Column("consent_version", sa.Integer()))
    op.create_check_constraint("ck_recommendation_profiles_consent_state", "recommendation_profiles", STATE)
    op.execute("CREATE SCHEMA rh_team AUTHORIZATION rh_owner")
    op.execute("REVOKE ALL ON SCHEMA rh_team FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA rh_team TO rh_recommend, rh_app")
    op.execute("GRANT USAGE ON SCHEMA public, rh_private TO rh_recommend")
    for signature in SHARED:
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO rh_recommend")
    for table, (columns, predicate) in READ_SCOPES.items():
        op.execute(f"GRANT SELECT ({columns}) ON public.{table} TO rh_recommend")
        op.execute(f"CREATE POLICY rh019_read ON public.{table} FOR SELECT TO rh_recommend USING ({predicate})")
    op.execute(f"GRANT INSERT ({PROFILE_COLUMNS}), UPDATE ({WRITABLE_COLUMNS}) ON public.recommendation_profiles TO rh_recommend")
    op.execute("""
        CREATE POLICY rh019_profile_insert ON public.recommendation_profiles FOR INSERT TO rh_recommend
            WITH CHECK (user_id = rh_private.actor_id());
        CREATE POLICY rh019_profile_update ON public.recommendation_profiles FOR UPDATE TO rh_recommend
            USING (user_id = rh_private.actor_id()) WITH CHECK (user_id = rh_private.actor_id());
    """)
    op.execute(HISTORY)
    op.execute(LIFECYCLE)
    op.execute(SCOPE)
    for signature in (*ENTRY_POINTS, *INTERNAL):
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"ALTER FUNCTION {signature} OWNER TO rh_recommend")
    for signature in ENTRY_POINTS:
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO rh_app")


def downgrade():
    op.execute(DOWNGRADE_GUARD)
    for signature in reversed((*INTERNAL[:1], *ENTRY_POINTS, *INTERNAL[1:])):
        op.execute(f"DROP FUNCTION {signature}")
    op.execute("DROP TABLE rh_private.recommendation_consent_events")
    op.execute("DROP POLICY rh019_profile_update ON public.recommendation_profiles")
    op.execute("DROP POLICY rh019_profile_insert ON public.recommendation_profiles")
    op.execute(f"REVOKE INSERT ({PROFILE_COLUMNS}), UPDATE ({WRITABLE_COLUMNS}) ON public.recommendation_profiles FROM rh_recommend")
    for table, (columns, _) in reversed(READ_SCOPES.items()):
        op.execute(f"DROP POLICY rh019_read ON public.{table}")
        op.execute(f"REVOKE SELECT ({columns}) ON public.{table} FROM rh_recommend")
    for signature in SHARED:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {signature} FROM rh_recommend")
    op.execute("REVOKE USAGE ON SCHEMA public, rh_private FROM rh_recommend")
    op.execute("DROP SCHEMA rh_team")
    op.drop_constraint("ck_recommendation_profiles_consent_state", "recommendation_profiles")
    for column in ("consent_version", "consent_withdrawn_at", "consent_granted_at"):
        op.drop_column("recommendation_profiles", column)
