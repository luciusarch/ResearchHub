"""Verify RH-020's PostgreSQL boundaries before serving restricted requests."""

from sqlalchemy import Connection, text


LIBRARY = {
    "sp_create_research_resource": ("bigint, text, text, text, text", ("resource_id", "edit_version")),
    "sp_edit_research_resource": ("bigint, bigint, bigint, text, text, text", ("edit_version",)),
}
MENTOR = {
    "sp_schedule_mentor_session": ("bigint, timestamp with time zone", ("session_id", "session_version")),
    "sp_reschedule_mentor_session": ("bigint, bigint, bigint, timestamp with time zone", ("session_version",)),
    "sp_complete_mentor_session": ("bigint, bigint, bigint, text", ("session_version",)),
    "sp_cancel_mentor_session": ("bigint, bigint, bigint", ("session_version",)),
    "fn_completed_mentor_feedback": ("bigint", ("session_id", "scheduled_at", "feedback")),
}
FEEDBACK = "fn_completed_mentor_feedback"


def library_boundary_is_safe(db: Connection) -> bool:
    tables = {
        row.relname: row for row in db.execute(text("""
            SELECT c.relname,
                   c.relrowsecurity AND c.relforcerowsecurity AS forced,
                   EXISTS (
                       SELECT FROM (VALUES ('rh_app'), ('rh_credential_reader')) AS roles(name)
                       WHERE pg_catalog.has_any_column_privilege(roles.name, c.oid, 'INSERT,UPDATE,REFERENCES')
                          OR pg_catalog.has_table_privilege(roles.name, c.oid, 'DELETE,TRUNCATE,TRIGGER')
                   ) AS runtime_write,
                   pg_catalog.has_any_column_privilege('rh_credential_reader', c.oid, 'SELECT') AS reader_data,
                   a.attname IS NOT NULL AS versioned,
                   pg_catalog.has_column_privilege('rh_app', c.oid, a.attnum, 'SELECT') AS app_version_read,
                   pg_catalog.col_description(c.oid, a.attnum) = 'RH-020 required runtime read' AS required_read
            FROM pg_catalog.pg_class AS c
            JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
            LEFT JOIN pg_catalog.pg_attribute AS a ON a.attrelid = c.oid AND NOT a.attisdropped
              AND a.attname = CASE c.relname WHEN 'research_resources' THEN 'edit_version'
                                           WHEN 'mentor_sessions' THEN 'session_version' END
            WHERE n.nspname = 'public' AND c.relname IN ('research_resources','mentor_sessions','audit_logs')
        """))
    }
    if set(tables) != {"research_resources", "mentor_sessions", "audit_logs"}:
        return False
    if any(not table.forced or table.runtime_write or table.reader_data for table in tables.values()):
        return False

    library, mentor = tables["research_resources"], tables["mentor_sessions"]
    if mentor.versioned and (not library.versioned or not mentor.app_version_read):
        return False
    if library.required_read and (not mentor.versioned or not library.app_version_read):
        return False
    expected = (LIBRARY if library.versioned else {}) | (MENTOR if mentor.versioned else {})
    installed = db.execute(text("""
        SELECT p.proname, pg_catalog.oidvectortypes(p.proargtypes) AS arguments,
            ARRAY(SELECT p.proargnames[i] FROM pg_catalog.generate_subscripts(p.proargnames, 1) AS i
                  WHERE p.proargmodes[i] IN ('o','t') ORDER BY i) AS outputs,
            ARRAY(SELECT pg_catalog.format_type(p.proallargtypes[i], NULL)
                  FROM pg_catalog.generate_subscripts(p.proallargtypes, 1) AS i
                  WHERE p.proargmodes[i] IN ('o','t') ORDER BY i) AS output_types,
            p.prosecdef
              AND p.proconfig @> ARRAY['search_path=pg_catalog, pg_temp', 'row_security=on']
              AND pg_catalog.cardinality(p.proconfig) = 2
              AND CASE WHEN p.proname = :feedback THEN
                  p.prokind = 'f' AND p.provolatile = 's' AND p.proretset AND owner.rolname = 'rh_report'
                  ELSE p.prokind = 'p' AND owner.rolname = 'rh_command' END
              AND NOT (owner.rolcanlogin OR owner.rolsuper OR owner.rolbypassrls OR owner.rolinherit
                    OR owner.rolcreatedb OR owner.rolcreaterole OR owner.rolreplication)
              AND NOT EXISTS (SELECT FROM pg_catalog.pg_auth_members AS m
                              WHERE m.member = owner.oid OR m.roleid = owner.oid)
              AND pg_catalog.has_function_privilege('rh_app', p.oid, 'EXECUTE')
              AND NOT pg_catalog.has_function_privilege('rh_credential_reader', p.oid, 'EXECUTE')
              AND NOT EXISTS (
                   SELECT FROM pg_catalog.aclexplode(COALESCE(p.proacl, pg_catalog.acldefault('f',p.proowner))) AS acl
                   WHERE acl.privilege_type = 'EXECUTE' AND acl.grantee <> p.proowner
                     AND (acl.grantee <> 'rh_app'::pg_catalog.regrole OR acl.is_grantable)
              ) AS protected
        FROM pg_catalog.pg_proc AS p
        JOIN pg_catalog.pg_roles AS owner ON owner.oid = p.proowner
        WHERE p.pronamespace = 'public'::pg_catalog.regnamespace
          AND p.proname = ANY(:names)
    """), {"feedback": FEEDBACK, "names": [*LIBRARY, *MENTOR]}).all()
    if len(installed) != len(expected) or {row.proname for row in installed} != expected.keys():
        return False
    return all(
        row.protected
        and (row.arguments, tuple(row.outputs)) == expected[row.proname]
        and row.output_types == (["bigint", "timestamp with time zone", "text"] if row.proname == FEEDBACK
                                 else ["bigint"] * len(row.outputs))
        for row in installed
    )
