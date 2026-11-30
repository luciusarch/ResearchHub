from datetime import timedelta
from decimal import Decimal

from .fixtures import (
    LATER, START, add_budget, add_expense, add_member, add_opportunity,
    add_project, approve, execute, expect_error, reject,
)


def approved_total(connection, budget):
    return execute(connection, """
        SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE budget_id = :id AND status = 'approved'
    """, id=budget).scalar_one()


def test_budget_exact_limit_overflow_and_approved_cancellation(integrity_engine, participants):
    owner, reviewer, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        budget = add_budget(connection, project, allocated=Decimal("100.10"))
        first = add_expense(connection, budget, owner, Decimal("60.06"))
        second = add_expense(connection, budget, owner, Decimal("40.04"))
        extra = add_expense(connection, budget, owner, Decimal("0.01"))
        assert approved_total(connection, budget) == 0
        approve(connection, first, reviewer)
        approve(connection, second, reviewer)
        assert approved_total(connection, budget) == Decimal("100.10")
        with expect_error("P2001", "rh004_budget_limit"), connection.begin_nested():
            approve(connection, extra, reviewer)
        reject(connection, "P2001", "rh004_budget_limit", """
            UPDATE budgets SET allocated_amount = 100.09 WHERE id = :id
        """, id=budget)
        reject(connection, "P2001", "rh004_expense_history", """
            UPDATE expenses SET amount = 0.01 WHERE id = :id
        """, id=second)
        reject(connection, "P2001", "rh004_expense_history", """
            UPDATE expenses SET status = 'cancelled', decided_by = NULL, decided_at = NULL WHERE id = :id
        """, id=second)
        reject(connection, "P2001", "rh004_expense_delete", "DELETE FROM expenses WHERE id = :id", id=second)
        execute(connection, "UPDATE expenses SET status = 'cancelled' WHERE id = :id", id=second)
        approve(connection, extra, reviewer)

    with integrity_engine.connect() as connection:
        assert approved_total(connection, budget) == Decimal("60.07")
        assert execute(connection, """
            SELECT amount, status, decided_by, decided_at FROM expenses WHERE id = :id
        """, id=second).one() == (Decimal("40.04"), "cancelled", reviewer, LATER)


def test_zero_budget_self_approval_and_currency_history(integrity_engine, participants):
    owner, reviewer, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        budget = add_budget(connection, project, allocated=0)
        execute(connection, "UPDATE budgets SET currency = 'USD' WHERE id = :id", id=budget)
        with expect_error("23514", "ck_expenses_amount"), connection.begin_nested():
            add_expense(connection, budget, owner, "NaN")
        expense = add_expense(connection, budget, owner, 1)
        with expect_error("23514", "ck_expenses_no_self_approval"), connection.begin_nested():
            approve(connection, expense, owner)
        with expect_error("P2001", "rh004_budget_limit"), connection.begin_nested():
            approve(connection, expense, reviewer)
        reject(connection, "P2001", "rh004_budget_currency",
               "UPDATE budgets SET currency = 'TRY' WHERE id = :id", id=budget)
        reject(connection, "P2001", "rh004_expense_history", """
            UPDATE expenses SET status = 'cancelled', decided_by = :reviewer, decided_at = :later WHERE id = :id
        """, reviewer=reviewer, later=LATER, id=expense)
        execute(connection, """
            UPDATE expenses SET status = 'rejected', decided_by = :reviewer, decided_at = :later WHERE id = :id
        """, reviewer=reviewer, later=LATER, id=expense)
        with expect_error("P2001", "rh004_expense_state"), connection.begin_nested():
            approve(connection, expense, reviewer)

    with integrity_engine.connect() as connection:
        assert approved_total(connection, budget) == 0
        assert execute(connection, "SELECT currency FROM budgets WHERE id = :id", id=budget).scalar_one() == "USD"
        assert execute(connection, "SELECT status FROM expenses WHERE id = :id", id=expense).scalar_one() == "rejected"


def test_multirow_budget_write_rolls_back_all_expense_approvals(integrity_engine, participants):
    owner, reviewer, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        budget = add_budget(connection, project, allocated=5)
        for _ in range(2):
            add_expense(connection, budget, owner, amount=3)

    with expect_error("P2001", "rh004_budget_limit"), integrity_engine.begin() as connection:
        execute(connection, """
            UPDATE expenses SET status = 'approved', decided_by = :reviewer, decided_at = :later
            WHERE budget_id = :id
        """, reviewer=reviewer, later=LATER, id=budget)

    with integrity_engine.connect() as connection:
        assert approved_total(connection, budget) == 0
        assert execute(connection, """
            SELECT COUNT(*) FROM expenses WHERE budget_id = :id AND status = 'pending'
        """, id=budget).scalar_one() == 2


ADD_APPLICATION = """
    INSERT INTO applications (project_id, opportunity_id, submitted_by, submitted_at, status)
    VALUES (:p, :o, :user, COALESCE(:at, statement_timestamp()), 'submitted') RETURNING id
"""


def test_application_window_history_and_duplicate_uniqueness(integrity_engine, participants):
    owner, peer, _, _ = participants
    with integrity_engine.begin() as connection:
        opportunity = add_opportunity(connection, owner)
        project = add_project(connection, owner, opportunity=opportunity)
        add_member(connection, project, peer)
        connection_params = dict(p=project, o=opportunity, user=owner, at=None)
        reject(connection, "P2001", "rh004_application_submitter", ADD_APPLICATION,
               **(connection_params | {"user": peer}))
        application = execute(connection, ADD_APPLICATION, **connection_params).scalar_one()
        reject(connection, "23505", "uq_applications_project_id_opportunity_id", ADD_APPLICATION, **connection_params)
        reject(connection, "P2001", "rh004_application_state", """
            UPDATE applications SET status = 'accepted' WHERE id = :id
        """, id=application)
        execute(connection, "UPDATE opportunities SET status = 'closed' WHERE id = :id", id=opportunity)
        execute(connection, "UPDATE applications SET status = 'under_review' WHERE id = :id", id=application)
        execute(connection, "UPDATE applications SET status = 'accepted' WHERE id = :id", id=application)
        reject(connection, "P2001", "rh004_application_history", """
            UPDATE applications SET submitted_at = submitted_at - interval '1 day' WHERE id = :id
        """, id=application)
        reject(connection, "P2001", "rh004_application_delete", """
            DELETE FROM applications WHERE id = :id
        """, id=application)
        new_project = add_project(connection, owner, opportunity=opportunity)
        reject(connection, "P2001", "rh004_application_window", ADD_APPLICATION,
               **(connection_params | {"p": new_project}))

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT status FROM applications WHERE id = :id", id=application).scalar_one() == "accepted"


def test_forged_submission_and_archived_project_rejected(integrity_engine, participants):
    owner, _, _, _ = participants
    with integrity_engine.begin() as connection:
        clock = execute(connection, "SELECT clock_timestamp()").scalar_one()
        expired_start = clock - timedelta(days=2)
        expired_end = clock - timedelta(days=1)
        expired = add_opportunity(connection, owner, opens=expired_start, closes=expired_end)
        late = add_project(connection, owner, opportunity=expired)
        reject(connection, "P2001", "rh004_application_window", ADD_APPLICATION,
               p=late, o=expired, user=owner, at=expired_start)

        opens = clock - timedelta(minutes=5)
        closes = clock + timedelta(hours=1)
        current = add_opportunity(connection, owner, opens=opens, closes=closes)
        current_project = add_project(connection, owner, opportunity=current)
        reject(connection, "P2001", "rh004_application_window", ADD_APPLICATION,
               p=current_project, o=current, user=owner, at=closes)
        reject(connection, "P2001", "rh004_application_window", ADD_APPLICATION,
               p=current_project, o=current, user=owner, at=opens - timedelta(microseconds=1))
        execute(connection, ADD_APPLICATION, p=current_project, o=current, user=owner, at=opens)

        archived = add_project(connection, owner, opportunity=current)
        execute(connection, "UPDATE projects SET status = 'archived' WHERE id = :id", id=archived)
        reject(connection, "P2001", "rh004_application_project_state", ADD_APPLICATION,
               p=archived, o=current, user=owner, at=None)


def test_writable_cte_cannot_insert_expense_before_its_budget(integrity_engine, participants):
    owner, _, _, _ = participants
    with integrity_engine.begin() as connection:
        project = add_project(connection, owner)
        reject(connection, "23503", "fk_expenses_budget_id_budgets", """
            WITH early_expense AS (
                INSERT INTO expenses (budget_id, requester_id, category, amount, status, submitted_at)
                VALUES (:budget, :owner, 'Fixture', 1, 'pending', :start)
                RETURNING budget_id
            )
            INSERT INTO budgets (id, project_id, allocated_amount, currency) OVERRIDING SYSTEM VALUE
            SELECT budget_id, :project, 3, 'TRY' FROM early_expense
        """, budget=501, owner=owner, start=START, project=project)

    with integrity_engine.connect() as connection:
        assert execute(connection, "SELECT count(*) FROM budgets").scalar_one() == 0
        assert execute(connection, "SELECT count(*) FROM expenses").scalar_one() == 0


def test_null_application_project_preserves_not_null_contract(integrity_engine, participants):
    owner, _, _, _ = participants
    with integrity_engine.begin() as connection:
        opportunity = add_opportunity(connection, owner)
        reject(connection, "23502", None, ADD_APPLICATION, p=None, o=opportunity, user=owner, at=None)
