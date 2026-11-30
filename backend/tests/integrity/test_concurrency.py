"""Exercise overlapping PostgreSQL transactions and inspect committed state."""

import json
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, dataclass
from queue import Queue
from threading import Event
from time import monotonic

import pytest
from sqlalchemy.exc import DBAPIError

from .fixtures import (
    LATER,
    add_advisor,
    add_budget,
    add_expense,
    add_member,
    add_opportunity,
    add_project,
    add_user,
    execute,
)


@dataclass(frozen=True)
class Write:
    label: str
    sql: str


@dataclass(frozen=True)
class Outcome:
    result: str
    affected_rows: int | None = None
    sqlstate: str | None = None
    constraint: str | None = None
    phase: str | None = None


def bounded_writer(connection):
    connection.exec_driver_sql("SET LOCAL lock_timeout = '8s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
    assert connection.exec_driver_sql("SHOW transaction_isolation").scalar_one() == "read committed"
    return connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()


def finish(transaction, connection, write, params):
    phase = "statement"
    try:
        affected_rows = execute(connection, write.sql, **params).rowcount
        phase = "commit"
        transaction.commit()
    except DBAPIError as error:
        transaction.rollback()
        return Outcome(
            "rolled_back",
            sqlstate=error.orig.sqlstate,
            constraint=error.orig.diag.constraint_name,
            phase=phase,
        )
    return Outcome("committed", affected_rows=affected_rows)


def observe_blocker(observer, blocker, blocked, contender: Future):
    # PostgreSQL's lock manager, not timing alone, establishes actual overlap.
    poll = Event()
    deadline = monotonic() + 5
    while monotonic() < deadline:
        blockers = execute(
            observer, "SELECT pg_blocking_pids(:pid)", pid=blocked
        ).scalar_one()
        if blocker in blockers:
            return blockers
        if contender.done():
            pytest.fail(f"Contender finished before waiting: {contender.result()}")
        poll.wait(0.015)
    pytest.fail(f"Backend {blocked} did not wait for backend {blocker}")


def race(engine, *, name, initial, first, second, params, final_sql, expected,
         second_result, repetition=1):
    """Hold A's successful write open until a third session observes B waiting."""
    contender_pid = Queue(maxsize=1)

    def run_contender():
        with engine.connect() as connection, connection.begin() as transaction:
            contender_pid.put(bounded_writer(connection))
            return finish(transaction, connection, second, params)

    with ThreadPoolExecutor(max_workers=1) as executor:
        # Exiting this inner context on failure releases the first writer before
        # the executor joins the worker.
        with engine.connect() as observer, engine.connect() as first_conn:
            with first_conn.begin() as transaction:
                a_pid = bounded_writer(first_conn)
                a_rows = execute(first_conn, first.sql, **params).rowcount
                contender = executor.submit(run_contender)
                b_pid = contender_pid.get(timeout=5)
                observer_pid = observer.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
                assert len({a_pid, b_pid, observer_pid}) == 3
                blockers = observe_blocker(observer, a_pid, b_pid, contender)
                transaction.commit()
            actual_second = contender.result(timeout=12)
            # A new observer transaction reads state after both outcomes on an
            # independent physical connection.
            observer.rollback()
            final_state = dict(execute(observer, final_sql, **params).mappings().one())

    assert a_rows == 1
    assert actual_second == second_result
    assert final_state == expected
    print("RH004_RACE " + json.dumps({
        "scenario": name,
        "repetition": repetition,
        "initial_state": initial,
        "transaction_a": {
            "connection": a_pid,
            "operation": first.label,
            **asdict(Outcome("committed", affected_rows=a_rows)),
        },
        "transaction_b": {
            "connection": b_pid,
            "operation": second.label,
            **asdict(actual_second),
        },
        "overlap": {"observer_connection": observer_pid, "b_blocked_by": blockers},
        "final_state": final_state,
    }, sort_keys=True, default=str))


def conflict(constraint):
    return Outcome("rolled_back", sqlstate="P2001", constraint=constraint, phase="statement")


ADD_MEMBER = Write("Insert an active member", """
    INSERT INTO public.project_members (project_id, user_id, member_role, joined_at)
    VALUES (:project, :first_member, 'member', clock_timestamp())
""")


def create_project(connection, *, limit=3, linked=False, archived=False):
    leader, first_member, second_member = (
        add_user(connection, f"{name}@example.invalid")
        for name in ("leader", "member-a", "member-b")
    )
    opportunity = add_opportunity(connection, leader, limit=limit) if linked else None
    project = add_project(
        connection, leader, opportunity=opportunity, capacity=limit, leader=not archived
    )
    if archived:
        execute(connection, "UPDATE public.projects SET status = 'archived' WHERE id = :project",
                project=project)
    return dict(project=project, opportunity=opportunity, leader=leader,
                first_member=first_member, second_member=second_member)


ACTIVE_COUNT = """
    SELECT count(*) AS active_members,
           count(*) FILTER (WHERE user_id = :first_member) AS first_candidate_active,
           count(*) FILTER (WHERE user_id = :second_member) AS second_candidate_active
    FROM public.project_members
    WHERE project_id = :project AND ended_at IS NULL
"""


@pytest.mark.parametrize("repetition", [1, 2, 3])
def test_last_team_slot(integrity_engine, repetition):
    with integrity_engine.begin() as connection:
        params = create_project(connection, limit=2)
    race(
        integrity_engine, name="last_team_slot", repetition=repetition,
        initial="Independent project with active leader and limit 2.",
        first=ADD_MEMBER,
        second=Write("Insert another active member", ADD_MEMBER.sql.replace(":first_member", ":second_member")),
        params=params, final_sql=ACTIVE_COUNT,
        expected={"active_members": 2, "first_candidate_active": 1, "second_candidate_active": 0},
        second_result=conflict("rh004_team_capacity"),
    )


def test_slot_insertion_vs_reactivation(integrity_engine):
    with integrity_engine.begin() as connection:
        params = create_project(connection, limit=2)
        add_member(connection, params["project"], params["second_member"], ended=LATER)
    race(
        integrity_engine, name="slot_vs_reactivation",
        initial="Limit 2, one active leader and one historical member.",
        first=ADD_MEMBER,
        second=Write("Reactivate the historical member", """
            UPDATE public.project_members SET ended_at = NULL
            WHERE project_id = :project AND user_id = :second_member
        """),
        params=params, final_sql=ACTIVE_COUNT,
        expected={"active_members": 2, "first_candidate_active": 1, "second_candidate_active": 0},
        second_result=conflict("rh004_team_capacity"),
    )


@pytest.mark.parametrize("linked", [False, True], ids=["independent", "opportunity"])
def test_addition_vs_capacity_reduction(integrity_engine, linked):
    with integrity_engine.begin() as connection:
        params = create_project(connection, limit=3, linked=linked)
    if linked:
        second = Write("Reduce opportunity limit to 1", """
            UPDATE public.opportunities SET max_team_size = 1 WHERE id = :opportunity
        """)
        final_sql = """
            SELECT o.max_team_size AS capacity,
                   (SELECT count(*) FROM public.project_members
                    WHERE project_id = :project AND ended_at IS NULL) AS active_members
            FROM public.opportunities AS o WHERE o.id = :opportunity
        """
    else:
        second = Write("Reduce independent limit to 1", """
            UPDATE public.projects SET independent_team_limit = 1 WHERE id = :project
        """)
        final_sql = """
            SELECT p.independent_team_limit AS capacity,
                   (SELECT count(*) FROM public.project_members
                    WHERE project_id = :project AND ended_at IS NULL) AS active_members
            FROM public.projects AS p WHERE p.id = :project
        """
    scope = "opportunity" if linked else "independent"
    race(
        integrity_engine, name=f"addition_vs_{scope}_capacity_reduction",
        initial=f"{scope.capitalize()} capacity 3 with one active leader.",
        first=ADD_MEMBER, second=second, params=params, final_sql=final_sql,
        expected={"capacity": 3, "active_members": 2},
        second_result=conflict("rh004_team_capacity"),
    )


def test_competing_leaders(integrity_engine):
    with integrity_engine.begin() as connection:
        params = create_project(connection, archived=True)
    leader_sql = ADD_MEMBER.sql.replace("'member'", "'leader'")
    race(
        integrity_engine, name="competing_leaders",
        initial="Archived project with capacity 3 and no active leader.",
        first=Write("Insert first active leader", leader_sql),
        second=Write("Insert second active leader", leader_sql.replace(":first_member", ":second_member")),
        params=params,
        final_sql="""
            SELECT count(*) AS active_leaders, min(user_id) AS leader
            FROM public.project_members
            WHERE project_id = :project AND member_role = 'leader' AND ended_at IS NULL
        """,
        expected={"active_leaders": 1, "leader": params["first_member"]},
        second_result=Outcome("rolled_back", sqlstate="23505",
                              constraint="ux_project_members_active_leader", phase="statement"),
    )


@pytest.mark.parametrize("repetition", [1, 2, 3])
def test_task_assignment_vs_membership_end(integrity_engine, repetition):
    with integrity_engine.begin() as connection:
        params = create_project(connection)
        execute(connection, ADD_MEMBER.sql, **params)
    race(
        integrity_engine, name="task_assignment_vs_membership_end", repetition=repetition,
        initial="Active member without assigned tasks.",
        first=Write("End the membership", """
            UPDATE public.project_members SET ended_at = clock_timestamp()
            WHERE project_id = :project AND user_id = :first_member
        """),
        second=Write("Create a task assigned to that member", """
            INSERT INTO public.tasks (project_id, assignee_id, title, priority, status, updated_at)
            VALUES (:project, :first_member, 'test task', 'normal', 'todo', clock_timestamp())
        """),
        params=params,
        final_sql="""
            SELECT ended_at IS NOT NULL AS member_ended,
                   (SELECT count(*) FROM public.tasks WHERE project_id = :project) AS tasks
            FROM public.project_members
            WHERE project_id = :project AND user_id = :first_member
        """,
        expected={"member_ended": True, "tasks": 0},
        second_result=conflict("ri_tasks_active_assignee"),
    )


def test_session_scheduling_vs_advisor_end(integrity_engine):
    with integrity_engine.begin() as connection:
        params = create_project(connection)
        add_advisor(connection, params["project"], params["first_member"])
    race(
        integrity_engine, name="session_scheduling_vs_advisor_end",
        initial="Active advisor without scheduled sessions.",
        first=Write("End the advisor assignment", """
            UPDATE public.project_advisors SET ended_at = clock_timestamp()
            WHERE project_id = :project AND advisor_id = :first_member
        """),
        second=Write("Schedule a session with that advisor", """
            INSERT INTO public.mentor_sessions (project_id, advisor_id, scheduled_at, status)
            VALUES (:project, :first_member, clock_timestamp() + interval '1 day', 'scheduled')
        """),
        params=params,
        final_sql="""
            SELECT ended_at IS NOT NULL AS advisor_ended,
                   (SELECT count(*) FROM public.mentor_sessions WHERE project_id = :project) AS sessions
            FROM public.project_advisors
            WHERE project_id = :project AND advisor_id = :first_member
        """,
        expected={"advisor_ended": True, "sessions": 0},
        second_result=conflict("ri_mentor_sessions_active_advisor"),
    )


APPROVE_FIRST = Write("Approve the first pending expense", """
    UPDATE public.expenses
    SET status = 'approved', decided_by = :leader, decided_at = clock_timestamp()
    WHERE id = :first_expense AND status = 'pending'
""")


def create_budget(connection, *, allocate=100, first_approved=False):
    params = create_project(connection)
    budget = add_budget(connection, params["project"], allocated=allocate)
    params["budget"] = budget
    for name in ("first_expense", "second_expense"):
        params[name] = add_expense(connection, budget, params["first_member"], amount=60)
    if first_approved:
        execute(connection, APPROVE_FIRST.sql, **params)
    return params


FINANCE_STATE = """
    SELECT b.allocated_amount::int AS allocation,
           sum(e.amount) FILTER (WHERE e.status = 'approved')::int AS approved_total,
           max(e.status) FILTER (WHERE e.id = :first_expense) AS first_status,
           max(e.status) FILTER (WHERE e.id = :second_expense) AS second_status
    FROM public.budgets AS b JOIN public.expenses AS e ON e.budget_id = b.id
    WHERE b.id = :budget GROUP BY b.id
"""


@pytest.mark.parametrize("repetition", [1, 2, 3])
def test_two_approvals_above_budget(integrity_engine, repetition):
    with integrity_engine.begin() as connection:
        params = create_budget(connection)
    race(
        integrity_engine, name="two_approvals_above_budget", repetition=repetition,
        initial="Allocation 100 and two pending expenses of 60 each.",
        first=APPROVE_FIRST,
        second=Write("Approve the second pending expense", APPROVE_FIRST.sql.replace(
            ":first_expense", ":second_expense"
        )),
        params=params, final_sql=FINANCE_STATE,
        expected={"allocation": 100, "approved_total": 60,
                  "first_status": "approved", "second_status": "pending"},
        second_result=conflict("rh004_budget_limit"),
    )


def test_two_approvals_of_same_expense(integrity_engine):
    with integrity_engine.begin() as connection:
        params = create_budget(connection)
    race(
        integrity_engine, name="two_approvals_of_same_expense",
        initial="Allocation 100 and first expense pending for amount 60.",
        first=APPROVE_FIRST,
        second=Write("Attempt a second approval with a different decider", """
            UPDATE public.expenses
            SET status = 'approved', decided_by = :second_member, decided_at = clock_timestamp()
            WHERE id = :first_expense
        """),
        params=params,
        final_sql="""
            SELECT e.status AS first_status, e.decided_by,
                   (SELECT sum(amount)::int FROM public.expenses
                    WHERE budget_id = :budget AND status = 'approved') AS approved_total
            FROM public.expenses AS e WHERE e.id = :first_expense
        """,
        expected={"first_status": "approved", "decided_by": params["leader"], "approved_total": 60},
        second_result=conflict("rh004_expense_state"),
    )


def test_approval_vs_budget_reduction(integrity_engine):
    with integrity_engine.begin() as connection:
        params = create_budget(connection)
    race(
        integrity_engine, name="approval_vs_budget_reduction",
        initial="Allocation 100, pending expense 60, no approved expenses.",
        first=APPROVE_FIRST,
        second=Write("Reduce allocation below newly approved total", """
            UPDATE public.budgets SET allocated_amount = 50 WHERE id = :budget
        """),
        params=params, final_sql=FINANCE_STATE,
        expected={"allocation": 100, "approved_total": 60,
                  "first_status": "approved", "second_status": "pending"},
        second_result=conflict("rh004_budget_limit"),
    )


def test_approval_vs_cancellation(integrity_engine):
    with integrity_engine.begin() as connection:
        params = create_budget(connection, first_approved=True)
    race(
        integrity_engine, name="approval_vs_cancellation",
        initial="Allocation 100, approved expense 60, and another 60 pending.",
        first=Write("Cancel approved expense while preserving its decision", """
            UPDATE public.expenses SET status = 'cancelled' WHERE id = :first_expense
        """),
        second=Write("Approve second pending expense using released budget", APPROVE_FIRST.sql.replace(
            ":first_expense", ":second_expense"
        )),
        params=params, final_sql=FINANCE_STATE,
        expected={"allocation": 100, "approved_total": 60,
                  "first_status": "cancelled", "second_status": "approved"},
        second_result=Outcome("committed", affected_rows=1),
    )


def test_submission_vs_opportunity_closure(integrity_engine):
    with integrity_engine.begin() as connection:
        params = create_project(connection, linked=True)
    race(
        integrity_engine, name="submission_vs_opportunity_closure",
        initial="Open opportunity with one linked project and its active leader.",
        first=Write("Close the opportunity", """
            UPDATE public.opportunities SET status = 'closed' WHERE id = :opportunity
        """),
        second=Write("Submit application as the active leader", """
            INSERT INTO public.applications (project_id, opportunity_id, submitted_by, submitted_at, status)
            VALUES (:project, :opportunity, :leader, clock_timestamp(), 'submitted')
        """),
        params=params,
        final_sql="""
            SELECT o.status,
                   (SELECT count(*) FROM public.applications WHERE project_id = :project) AS applications
            FROM public.opportunities AS o WHERE o.id = :opportunity
        """,
        expected={"status": "closed", "applications": 0},
        second_result=conflict("rh004_application_window"),
    )


def test_project_date_change_vs_child_creation(integrity_engine):
    with integrity_engine.begin() as connection:
        params = create_project(connection)
    race(
        integrity_engine, name="project_date_change_vs_child_creation",
        initial="Project starts 2026-01-01 00:00 UTC with no tasks or milestones.",
        first=Write("Move the empty project's start to 2026-01-03 UTC", """
            UPDATE public.projects SET starts_at = TIMESTAMPTZ '2026-01-03 00:00+00'
            WHERE id = :project
        """),
        second=Write("Create a milestone on 2026-01-02 UTC", """
            INSERT INTO public.milestones (project_id, title, due_at, status)
            VALUES (:project, 'test milestone', TIMESTAMPTZ '2026-01-02 00:00+00', 'open')
        """),
        params=params,
        final_sql="""
            SELECT starts_at = TIMESTAMPTZ '2026-01-03 00:00+00' AS start_changed,
                   (SELECT count(*) FROM public.milestones WHERE project_id = :project) AS milestones
            FROM public.projects WHERE id = :project
        """,
        expected={"start_changed": True, "milestones": 0},
        second_result=conflict("ri_milestones_project_start"),
    )
