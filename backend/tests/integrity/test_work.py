from .fixtures import LATER, START, add_advisor, add_member, add_project, add_task, execute, expect_error, reject
from .test_team import end_member


def add_session(connection, project, advisor):
    return execute(connection, """
        INSERT INTO mentor_sessions (project_id, advisor_id, scheduled_at, status)
        VALUES (:p, :advisor, :time, 'scheduled') RETURNING id
    """, p=project, advisor=advisor, time=LATER).scalar_one()


def end_advisor(connection, project, advisor):
    execute(connection, """
        UPDATE project_advisors
        SET ended_at = :ending WHERE project_id = :p AND advisor_id = :advisor
    """, ending=LATER, p=project, advisor=advisor)


def test_task_assignment_and_atomic_membership_end(integrity_engine, participants):
    owner, peer, reserve, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        add_member(connection, project, peer)
        add_member(connection, project, reserve, ended=LATER)
        task = add_task(connection, project, peer)
        completed = add_task(connection, project, peer)
        execute(connection, """
            UPDATE tasks SET status = 'done', completed_at = :later WHERE id = :id
        """, later=LATER, id=completed)
        with expect_error("P2001", "ri_tasks_active_assignee"), connection.begin_nested():
            add_task(connection, project, reserve)
        reject(connection, "P2001", "ri_tasks_active_assignee",
               "UPDATE tasks SET assignee_id = :reserve WHERE id = :id", reserve=reserve, id=task)
        with expect_error("23503", "fk_tasks_project_id_assignee_id_project_members"), connection.begin_nested():
            add_task(connection, project, -1)

    with expect_error("P2001", "ri_tasks_active_assignee"), integrity_engine.begin() as connection:
        end_member(connection, project, peer)

    with integrity_engine.begin() as connection:
        assert execute(connection, """
            SELECT ended_at FROM project_members WHERE project_id = :p AND user_id = :peer
        """, p=project, peer=peer).scalar_one() is None
        execute(connection, "UPDATE tasks SET assignee_id = :owner WHERE id = :id", owner=owner, id=task)
        end_member(connection, project, peer)

    with integrity_engine.connect() as connection:
        assert execute(connection, """
            SELECT ended_at FROM project_members WHERE project_id = :p AND user_id = :peer
        """, p=project, peer=peer).scalar_one() == LATER
        assert execute(connection, """
            SELECT assignee_id, status, completed_at FROM tasks WHERE id = :id
        """, id=completed).one() == (peer, "done", LATER)
        assert execute(connection, "SELECT assignee_id FROM tasks WHERE id = :id", id=task).scalar_one() == owner


def test_advisor_end_requires_resolving_scheduled_sessions(integrity_engine, participants):
    owner, advisor, former, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        add_advisor(connection, project, advisor)
        add_advisor(connection, project, former, ended=LATER)
        scheduled = add_session(connection, project, advisor)
        completed = add_session(connection, project, advisor)
        execute(connection, "UPDATE mentor_sessions SET status = 'completed' WHERE id = :id", id=completed)
        with expect_error("P2001", "ri_mentor_sessions_active_advisor"), connection.begin_nested():
            add_session(connection, project, former)
        reject(connection, "P2001", "ri_mentor_sessions_active_advisor", """
            UPDATE mentor_sessions SET advisor_id = :advisor WHERE id = :id
        """, advisor=former, id=scheduled)
        reject(connection, "23514", "ck_project_advisors_interval", """
            UPDATE project_advisors SET ended_at = assigned_at - interval '1 second'
            WHERE project_id = :p AND advisor_id = :advisor
        """, p=project, advisor=advisor)

    with expect_error("P2001", "ri_mentor_sessions_active_advisor"), integrity_engine.begin() as connection:
        end_advisor(connection, project, advisor)

    with integrity_engine.begin() as connection:
        assert execute(connection, """
            SELECT ended_at FROM project_advisors WHERE project_id = :p AND advisor_id = :advisor
        """, p=project, advisor=advisor).scalar_one() is None
        end_advisor(connection, project, advisor)
        execute(connection, "UPDATE mentor_sessions SET status = 'cancelled' WHERE id = :id", id=scheduled)

    with integrity_engine.connect() as connection:
        assert execute(connection, """
            SELECT status, advisor_id FROM mentor_sessions WHERE id = :id
        """, id=completed).one() == ("completed", advisor)
        assert execute(connection, """
            SELECT ended_at FROM project_advisors WHERE project_id = :p AND advisor_id = :advisor
        """, p=project, advisor=advisor).scalar_one() == LATER


def test_work_date_boundaries_and_parent_changes(integrity_engine, participants):
    owner, _, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        execute(connection, "UPDATE projects SET target_end_at = starts_at WHERE id = :p", p=project)
        reject(connection, "23514", "ck_projects_date_order", """
            UPDATE projects SET target_end_at = starts_at - interval '1 second' WHERE id = :p
        """, p=project)
        execute(connection, "UPDATE projects SET target_end_at = NULL WHERE id = :p", p=project)
        reject(connection, "P2001", "ri_milestones_project_start", """
            INSERT INTO milestones (project_id, title, due_at, status)
            VALUES (:p, 'Fixture milestone', TIMESTAMPTZ '2026-01-01 02:59:59+03', 'open')
        """, p=project)
        milestone = execute(connection, """
            INSERT INTO milestones (project_id, title, due_at, status)
            VALUES (:p, 'Fixture milestone', TIMESTAMPTZ '2026-01-01 03:00:00+03', 'open')
            RETURNING id
        """, p=project).scalar_one()
        task = add_task(connection, project, due_at=None)
        reject(connection, "P2001", "ri_tasks_project_start", """
            UPDATE tasks SET due_at = TIMESTAMPTZ '2026-01-01 02:59:59+03' WHERE id = :id
        """, id=task)
        execute(connection, """
            UPDATE tasks SET due_at = TIMESTAMPTZ '2026-01-01 03:00:00+03' WHERE id = :id
        """, id=task)
        reject(connection, "P2001", "rh004_project_start", """
            UPDATE projects SET starts_at = starts_at - interval '1 second' WHERE id = :p
        """, p=project)
        execute(connection, """
            UPDATE projects SET starts_at = TIMESTAMPTZ '2026-01-01 03:00:00+03' WHERE id = :p
        """, p=project)

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT due_at FROM milestones WHERE id = :id", id=milestone).scalar_one() == START
        assert execute(connection, "SELECT due_at FROM tasks WHERE id = :id", id=task).scalar_one() == START


def test_task_completion_reopen_and_terminal_history(integrity_engine, participants):
    owner, _, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        with expect_error("P2001", "ri_tasks_transition"), connection.begin_nested():
            add_task(connection, project, state="done", completed_at=LATER)
        task = add_task(connection, project)
        reject(connection, "23514", "ck_tasks_completion",
               "UPDATE tasks SET status = 'done' WHERE id = :id", id=task)
        execute(connection, """
            UPDATE tasks SET status = 'done', completed_at = :completed WHERE id = :id
        """, completed=LATER, id=task)
        reject(connection, "23514", "ck_tasks_completion",
               "UPDATE tasks SET status = 'todo' WHERE id = :id", id=task)
        execute(connection, """
            UPDATE tasks SET status = 'todo', completed_at = NULL WHERE id = :id
        """, id=task)
        execute(connection, """
            UPDATE tasks SET status = 'done', completed_at = :completed WHERE id = :id
        """, completed=LATER, id=task)
        execute(connection, "UPDATE tasks SET status = 'archived' WHERE id = :id", id=task)
        reject(connection, "P2001", "ri_tasks_transition",
               "UPDATE tasks SET status = 'todo', completed_at = NULL WHERE id = :id", id=task)

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT status, completed_at FROM tasks WHERE id = :id", id=task).one() == (
            "archived", LATER,
        )


def test_milestone_and_session_terminal_transitions(integrity_engine, participants):
    owner, advisor, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        add_advisor(connection, project, advisor)
        reject(connection, "P2001", "ri_milestones_transition", """
            INSERT INTO milestones (project_id, title, due_at, status)
            VALUES (:p, 'Fixture milestone', :due, 'done')
        """, p=project, due=LATER)
        milestone = execute(connection, """
            INSERT INTO milestones (project_id, title, due_at, status)
            VALUES (:p, 'Fixture milestone', :due, 'open') RETURNING id
        """, p=project, due=LATER).scalar_one()
        execute(connection, "UPDATE milestones SET status = 'done' WHERE id = :id", id=milestone)
        reject(connection, "P2001", "ri_milestones_transition",
               "UPDATE milestones SET status = 'open' WHERE id = :id", id=milestone)
        session = add_session(connection, project, advisor)
        execute(connection, """
            UPDATE mentor_sessions SET status = 'completed' WHERE id = :id
        """, id=session)
        execute(connection, "UPDATE mentor_sessions SET feedback = 'Fixture feedback' WHERE id = :id", id=session)
        reject(connection, "P2001", "ri_mentor_sessions_transition",
               "UPDATE mentor_sessions SET status = 'scheduled' WHERE id = :id", id=session)


def test_writable_cte_cannot_validate_work_before_its_parent(integrity_engine, participants):
    owner, peer, _, _ = participants
    with integrity_engine.begin() as connection:
        reject(connection, "23503", "fk_tasks_project_id_projects", """
            WITH early_task AS (
                INSERT INTO tasks (project_id, title, priority, status, due_at, updated_at)
                VALUES (:id, 'Early task', 'normal', 'todo', :due, :due)
                RETURNING project_id
            )
            INSERT INTO projects (id, created_by, title, summary, starts_at, status,
                                  independent_team_limit, created_at) OVERRIDING SYSTEM VALUE
            SELECT project_id, :owner, 'Late project', 'Fixture', :start, 'planning', 3, :start
            FROM early_task
        """, id=501, owner=owner, due=START, start=LATER)
        project = add_project(connection, owner)
        reject(connection, "23503", "fk_tasks_project_id_assignee_id_project_members", """
            WITH early_task AS (
                INSERT INTO tasks (project_id, assignee_id, title, priority, status, updated_at)
                VALUES (:project, :peer, 'Early assignment', 'normal', 'todo', :start)
                RETURNING project_id, assignee_id
            )
            INSERT INTO project_members (project_id, user_id, member_role, joined_at, ended_at)
            SELECT project_id, assignee_id, 'member', :start, :end FROM early_task
        """, project=project, peer=peer, start=START, end=LATER)
        reject(connection, "23503", "fk_mentor_sessions_project_id_advisor_id_project_advisors", """
            WITH early_session AS (
                INSERT INTO mentor_sessions (project_id, advisor_id, scheduled_at, status)
                VALUES (:project, :peer, :end, 'scheduled')
                RETURNING project_id, advisor_id
            )
            INSERT INTO project_advisors (project_id, advisor_id, assigned_at, ended_at)
            SELECT project_id, advisor_id, :start, :end FROM early_session
        """, project=project, peer=peer, start=START, end=LATER)

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT id FROM projects").scalars().all() == [project]
        assert execute(connection, "SELECT count(*) FROM tasks").scalar_one() == 0
        assert execute(connection, "SELECT count(*) FROM mentor_sessions").scalar_one() == 0
        assert execute(connection, "SELECT count(*) FROM project_advisors").scalar_one() == 0
        assert execute(connection, "SELECT count(*) FROM project_members").scalar_one() == 1
