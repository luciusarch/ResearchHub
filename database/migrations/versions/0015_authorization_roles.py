"""Establish database-local ownership and close default privileges."""

from alembic import op

revision = "0015_authorization_roles"
down_revision = "0014_business_functions"
branch_labels = None
depends_on = None

ROLES = ("rh_owner", "rh_app", "rh_authz", "rh_command", "rh_report", "rh_mask", "rh_observer")

PREFLIGHT = """
DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT FROM pg_catalog.pg_roles WHERE rolname = current_user AND rolsuper
    ) THEN
        RAISE EXCEPTION 'RH-009 requires the separate bootstrap/migration administrator';
    END IF;
    IF EXISTS (
        SELECT FROM (VALUES
            ('rh_owner'), ('rh_app'), ('rh_authz'), ('rh_command'),
            ('rh_report'), ('rh_mask'), ('rh_observer')
        ) AS expected(name)
        LEFT JOIN pg_catalog.pg_roles AS r ON r.rolname = expected.name
        WHERE r.oid IS NULL OR r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
           OR r.rolreplication OR r.rolbypassrls OR r.rolinherit
           OR (r.rolcanlogin AND expected.name NOT IN ('rh_app', 'rh_observer'))
           OR EXISTS (
               SELECT FROM pg_catalog.pg_auth_members
               WHERE member = r.oid
                  OR (roleid = r.oid AND
                      (admin_option OR expected.name NOT IN ('rh_app', 'rh_observer')))
           )
           OR pg_catalog.has_database_privilege(r.oid, current_database(), 'CREATE')
    ) THEN
        RAISE EXCEPTION 'Provision and validate cluster roles using database/provision_roles.sql first';
    END IF;
    -- This database is dedicated to ResearchHub, but do not adopt an
    -- unexpected public table, routine or view when upgrading an existing DB.
    IF EXISTS (
        SELECT FROM pg_catalog.pg_class AS c
        JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind NOT IN ('i', 'I') AND c.relname NOT IN (
            'alembic_version', 'roles', 'users', 'user_roles', 'skills', 'user_skills',
            'opportunities', 'projects', 'project_members', 'project_skills', 'project_advisors',
            'milestones', 'tasks', 'research_resources', 'mentor_sessions', 'budgets', 'expenses',
            'applications', 'application_evaluations', 'audit_logs', 'recommendation_profiles',
            'v_project_progress', 'v_student_skills', 'v_team_workload', 'v_active_opportunities',
            'v_mentor_workload', 'v_project_budget_summary', 'v_project_success_stats',
            'v_masked_student_profiles',
            'applications_id_seq', 'audit_logs_id_seq', 'budgets_id_seq', 'expenses_id_seq',
            'mentor_sessions_id_seq', 'milestones_id_seq', 'opportunities_id_seq', 'projects_id_seq',
            'research_resources_id_seq', 'roles_id_seq', 'skills_id_seq', 'tasks_id_seq', 'users_id_seq'
        )
    ) OR EXISTS (
        SELECT FROM pg_catalog.pg_proc AS p
        JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public'
          AND (p.proname NOT IN (
            'fn_calculate_project_eval_score', 'fn_calculate_project_progress', 'fn_get_remaining_budget',
            'fn_mask_email', 'rh004_assert_active_leader', 'rh004_assert_budget_limit',
            'rh004_assert_team_capacity', 'rh004_check_membership_capacity', 'rh004_check_required_leader',
            'rh004_guard_advisor_assignment', 'rh004_guard_application', 'rh004_guard_budget',
            'rh004_guard_expense', 'rh004_guard_mentor_session', 'rh004_guard_milestone',
            'rh004_guard_opportunity', 'rh004_guard_project', 'rh004_guard_task',
            'rh004_lock_membership_write', 'rh004_lock_team', 'rh004_lock_work_project',
            'rh004_reject_truncate', 'rh004_require_read_committed',
            'rh004_validate_relationship_activity', 'rh004_verify_expense_total',
            'rh006_actor_id', 'rh006_has_role', 'rh006_lock_led_project', 'sp_add_project_member',
            'sp_approve_expense', 'sp_create_project', 'sp_submit_application', 'sp_update_task_status'
          ) OR EXISTS (SELECT FROM pg_catalog.pg_proc AS overloaded
                       WHERE overloaded.pronamespace = p.pronamespace
                         AND overloaded.proname = p.proname AND overloaded.oid <> p.oid))
    ) THEN
        RAISE EXCEPTION 'Review unexpected public objects before RH-009';
    END IF;
    IF EXISTS (
        SELECT FROM pg_catalog.pg_class AS c
        JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind IN ('r', 'v', 'S')
          AND c.relowner <> current_user::pg_catalog.regrole
    ) OR EXISTS (
        SELECT FROM pg_catalog.pg_proc AS p
        JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.proowner <> current_user::pg_catalog.regrole
    ) THEN
        RAISE EXCEPTION 'Apply RH-009 as the original database migration administrator';
    END IF;
    IF EXISTS (
        SELECT FROM pg_catalog.pg_namespace AS n
        WHERE n.nspname = 'public' AND (n.nspowner <> 'pg_database_owner'::pg_catalog.regrole
            OR EXISTS (
                SELECT FROM pg_catalog.aclexplode(n.nspacl) AS acl
                WHERE NOT (acl.grantee = n.nspowner OR (acl.grantee = 0 AND acl.privilege_type = 'USAGE'))
            ) OR NOT EXISTS (
                SELECT FROM pg_catalog.aclexplode(n.nspacl) AS acl
                WHERE acl.grantee = 0 AND acl.privilege_type = 'USAGE' AND NOT acl.is_grantable
            ))
    ) THEN
        RAISE EXCEPTION 'Review nonstandard public schema ownership or grants before RH-009';
    END IF;
    IF EXISTS (
        SELECT FROM pg_catalog.pg_default_acl AS d
        JOIN pg_catalog.pg_roles AS r ON r.oid = d.defaclrole
        WHERE r.rolname IN ('rh_owner', 'rh_app', 'rh_authz', 'rh_command', 'rh_report', 'rh_mask', 'rh_observer')
           OR (r.rolname = current_user AND d.defaclnamespace IN (0, 'public'::pg_catalog.regnamespace))
    ) THEN
        RAISE EXCEPTION 'Review nonstandard default ACLs before RH-009';
    END IF;
    IF EXISTS (
        SELECT FROM pg_catalog.pg_class AS c
        JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
        CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) AS acl
        WHERE n.nspname = 'public' AND acl.grantee <> c.relowner
    ) OR EXISTS (
        SELECT FROM pg_catalog.pg_attribute AS a
        JOIN pg_catalog.pg_class AS c ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND a.attacl IS NOT NULL
    ) OR EXISTS (
        SELECT FROM pg_catalog.pg_proc AS p
        JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
        CROSS JOIN LATERAL pg_catalog.aclexplode(p.proacl) AS acl
        WHERE n.nspname = 'public' AND acl.grantee <> p.proowner
    ) THEN
        RAISE EXCEPTION 'Review nonstandard protected object ACLs before RH-009';
    END IF;
END
$migration$;
"""

# Identity sequences follow the owner of their table automatically.
TRANSFER_OBJECTS = """
DO $ownership$
DECLARE
    object_record record;
BEGIN
    FOR object_record IN
        SELECT c.relname, CASE c.relkind WHEN 'v' THEN 'VIEW' ELSE 'TABLE' END AS kind
        FROM pg_catalog.pg_class AS c
        JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind IN ('r', 'v')
          AND c.relname <> 'alembic_version'
    LOOP
        EXECUTE pg_catalog.format(
            'ALTER %s public.%I OWNER TO %I', object_record.kind, object_record.relname, {owner}
        );
    END LOOP;
    FOR object_record IN
        SELECT p.proname, p.prokind, pg_catalog.pg_get_function_identity_arguments(p.oid) AS arguments
        FROM pg_catalog.pg_proc AS p
        JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public'
    LOOP
        EXECUTE pg_catalog.format(
            'ALTER %s public.%I(%s) OWNER TO %I',
            CASE object_record.prokind WHEN 'p' THEN 'PROCEDURE' ELSE 'FUNCTION' END,
            object_record.proname, object_record.arguments, {owner}
        );
    END LOOP;
END
$ownership$;
"""


def upgrade() -> None:
    op.execute(PREFLIGHT)
    op.execute(TRANSFER_OBJECTS.format(owner="'rh_owner'"))
    op.execute("ALTER SCHEMA public OWNER TO rh_owner")
    op.execute("REVOKE USAGE, CREATE ON SCHEMA public FROM PUBLIC")
    op.execute("CREATE SCHEMA rh_private AUTHORIZATION rh_owner")
    op.execute("CREATE SCHEMA rh_observation AUTHORIZATION rh_owner")
    op.execute("REVOKE ALL ON SCHEMA rh_private, rh_observation FROM PUBLIC")
    for role in ROLES:
        op.execute(f"ALTER DEFAULT PRIVILEGES FOR ROLE {role} REVOKE EXECUTE ON ROUTINES FROM PUBLIC")


def downgrade() -> None:
    op.execute("""
        DO $migration$
        BEGIN
            IF (SELECT relowner FROM pg_catalog.pg_class
                WHERE oid = 'public.alembic_version'::pg_catalog.regclass) <> current_user::pg_catalog.regrole
            THEN
                RAISE EXCEPTION 'Downgrade RH-009 as the original migration administrator';
            END IF;
        END
        $migration$;
    """)
    for role in reversed(ROLES):
        op.execute(f"ALTER DEFAULT PRIVILEGES FOR ROLE {role} GRANT EXECUTE ON ROUTINES TO PUBLIC")
    op.execute("DROP SCHEMA rh_observation")
    op.execute("DROP SCHEMA rh_private")
    op.execute("GRANT USAGE ON SCHEMA public TO PUBLIC")
    op.execute("ALTER SCHEMA public OWNER TO pg_database_owner")
    op.execute(TRANSFER_OBJECTS.format(owner="current_user"))
