from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError

from integrity.fixtures import LATER, add_expense, add_project, approve
from procedures.fixtures import account_with_role, execute, fixture_id, leader

from .fixtures import record, report_row


def test_budget_empty_zero_and_consumed_allocations(seeded):
    engine, manifest = seeded
    with engine.connect() as connection:
        for fixture in ("zero_allocation", "expense_free_budget", "fully_consumed_budget"):
            project = fixture_id(connection, manifest, fixture, "project_id")
            budget = fixture_id(connection, manifest, fixture, "budget_id")
            base = execute(connection, """
                SELECT currency, allocated_amount FROM public.budgets WHERE id = :b
            """, b=budget).one()
            expenses = execute(connection, """
                SELECT status, amount FROM public.expenses WHERE budget_id = :b
            """, b=budget).all()
            approved = sum((amount for state, amount in expenses if state == "approved"), Decimal("0.00"))
            pending = sum((amount for state, amount in expenses if state == "pending"), Decimal("0.00"))
            allocated = base.allocated_amount
            ratio = 100 * approved / allocated if allocated else Decimal("0")
            actual = report_row(connection, "v_project_budget_summary", project_id=project)
            assert actual == {
                "project_id": project, "currency": base.currency, "allocated_amount": allocated,
                "approved_amount": approved, "pending_amount": pending,
                "remaining_amount": allocated - approved,
                "utilization_pct": ratio.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            }
            if fixture == "zero_allocation":
                assert allocated == 0 and pending > 0 and actual["utilization_pct"] == 0
            elif fixture == "expense_free_budget":
                assert not expenses and approved == pending == 0 and actual["remaining_amount"] == allocated
            else:
                assert allocated == approved > 0 and actual["utilization_pct"] == 100
            record("VIEW", fixture=fixture, budget=actual)


def test_budget_keeps_currencies_separate_and_excludes_other_decisions(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        fan = fixture_id(connection, manifest, "fan_out", "project_id")
        fan_before = report_row(connection, "v_project_budget_summary", project_id=fan)
        requester = leader(connection, fan)
        decider = account_with_role(connection, "coordinator")
        project = add_project(connection, requester)
        budget = execute(connection, """
            INSERT INTO public.budgets (project_id, allocated_amount, currency)
            VALUES (:p, 3.00, 'EUR') RETURNING id
        """, p=project).scalar_one()
        approved = add_expense(connection, budget, requester, Decimal("1.00"))
        approve(connection, approved, decider)
        add_expense(connection, budget, requester, Decimal("2.00"))
        rejected = add_expense(connection, budget, requester, Decimal("9.00"))
        execute(connection, """
            UPDATE public.expenses SET status = 'rejected', decided_at = :later, decided_by = :actor
            WHERE id = :e
        """, later=LATER, actor=decider, e=rejected)
        cancelled = add_expense(connection, budget, requester, Decimal("11.00"))
        execute(connection, "UPDATE public.expenses SET status = 'cancelled' WHERE id = :e", e=cancelled)
        assert report_row(connection, "v_project_budget_summary", project_id=project) == {
            "project_id": project, "currency": "EUR", "allocated_amount": Decimal("3.00"),
            "approved_amount": Decimal("1.00"), "pending_amount": Decimal("2.00"),
            "remaining_amount": Decimal("2.00"), "utilization_pct": Decimal("33.33"),
        }
        assert report_row(connection, "v_project_budget_summary", project_id=fan) == fan_before


def test_pending_sum_can_exceed_the_maximum_single_expense(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "expense_free_budget", "project_id")
        budget = fixture_id(connection, manifest, "expense_free_budget", "budget_id")
        requester = leader(connection, project)
        maximum = Decimal("999999999999.99")
        add_expense(connection, budget, requester, maximum)
        add_expense(connection, budget, requester, maximum)
        # The individual amount typmod is too narrow for an unconstrained pending sum.
        with pytest.raises(DBAPIError) as overflow, connection.begin_nested():
            execute(connection, """
                SELECT CAST(sum(amount) AS numeric(14,2))
                FROM public.expenses WHERE budget_id = :b AND status = 'pending'
            """, b=budget)
        assert overflow.value.orig.sqlstate == "22003"
        actual = report_row(connection, "v_project_budget_summary", project_id=project)
        assert actual["pending_amount"] == Decimal("1999999999999.98")
        assert actual["remaining_amount"] == actual["allocated_amount"]
        record("REVIEW", case="pending_sum_exceeds_amount_typmod", sqlstate=overflow.value.orig.sqlstate,
               pending_amount=actual["pending_amount"])


def test_budget_withholds_authoritative_balance_when_expense_rls_is_active(seeded):
    engine, manifest = seeded
    role = f"rh007_partial_{uuid4().hex}"
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "fan_out", "project_id")
        owner_result = report_row(connection, "v_project_budget_summary", project_id=project)
        connection.exec_driver_sql(f'CREATE ROLE "{role}" NOLOGIN NOSUPERUSER NOBYPASSRLS')
        connection.exec_driver_sql(
            f'GRANT SELECT ON public.budgets, public.expenses, public.v_project_budget_summary TO "{role}"'
        )
        connection.exec_driver_sql("ALTER TABLE public.expenses ENABLE ROW LEVEL SECURITY")
        connection.exec_driver_sql("CREATE POLICY partial_test ON public.expenses FOR SELECT USING (status = 'pending')")
        connection.exec_driver_sql(f'SET LOCAL ROLE "{role}"')
        assert execute(connection, "SELECT row_security_active('public.expenses'::regclass)").scalar_one()
        naive_balance = execute(connection, """
            SELECT b.allocated_amount - COALESCE((
                SELECT sum(e.amount) FROM public.expenses e WHERE e.budget_id = b.id AND e.status = 'approved'
            ), 0) FROM public.budgets b WHERE b.project_id = :p
        """, p=project).scalar_one()
        assert owner_result["remaining_amount"] == Decimal("42.25") and naive_balance == Decimal("100.00")
        assert report_row(connection, "v_project_budget_summary", project_id=project) is None
        connection.rollback()
    record("REVIEW", case="partial_expense_rls", unguarded_visible_balance=naive_balance,
           authoritative_balance=owner_result["remaining_amount"], guarded_view_rows=0)


def test_publication_filters_and_rounds_the_score_at_report_grain(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        lookup = manifest["fixtures"]["application_without_evaluations"]["lookups"]["application_id"]
        application, project = execute(connection, """
            SELECT a.id, p.id FROM public.applications a JOIN public.projects p ON p.id = a.project_id
            WHERE p.title = :title
        """, title=lookup["project_title"]).one()
        assert report_row(connection, "v_project_success_stats", project_id=project) == {
            "project_id": project, "application_count": 1, "accepted_count": 0, "published_avg_score": None,
        }
        evaluators = execute(connection, """
            SELECT u.id FROM public.users u JOIN public.user_roles ur ON ur.user_id = u.id
            JOIN public.roles r ON r.id = ur.role_id WHERE r.code = 'evaluator' ORDER BY u.email LIMIT 3
        """).scalars().all()
        for evaluator, score, published, expected in zip(evaluators, (0, 100, 100), (True, True, False),
                                                          ("0.00", "50.00", "50.00"), strict=True):
            execute(connection, """
                INSERT INTO public.application_evaluations (application_id, evaluator_id, score, published_at)
                VALUES (:app, :user_id, :score, CASE WHEN :published THEN statement_timestamp() END)
            """, app=application, user_id=evaluator, score=score, published=published)
            assert report_row(connection, "v_project_success_stats", project_id=project) == {
                "project_id": project, "application_count": 1, "accepted_count": 0,
                "published_avg_score": Decimal(expected),
            }
        execute(connection, """
            UPDATE public.application_evaluations SET score = 0.01 WHERE application_id = :a AND evaluator_id = :u
        """, a=application, u=evaluators[1])
        result = report_row(connection, "v_project_success_stats", project_id=project)
        assert result["published_avg_score"] == Decimal("0.01")
        assert result["published_avg_score"].as_tuple().exponent == -2
