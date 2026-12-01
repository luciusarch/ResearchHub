from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from integrity.fixtures import LATER, add_expense, add_task, approve
from procedures.fixtures import account_with_role, execute, fixture_id, leader

from .fixtures import canonical_reports, record

CENT = Decimal("0.01")


def cents(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def eligible_progress(connection, project):
    tasks = execute(connection, "SELECT status FROM public.tasks WHERE project_id = :p", p=project).scalars().all()
    eligible = [status for status in tasks if status not in ("cancelled", "archived")]
    percentage = Decimal(100 * eligible.count("done")) / len(eligible) if eligible else Decimal(0)
    return cents(percentage)


def remaining_budget(connection, project):
    budget = execute(connection, """
        SELECT id, currency, allocated_amount FROM public.budgets WHERE project_id = :p
    """, p=project).one_or_none()
    if budget is None:
        return None, None
    expenses = execute(connection, """
        SELECT amount, status FROM public.expenses WHERE budget_id = :b
    """, b=budget.id).all()
    approved = sum(amount for amount, status in expenses if status == "approved")
    return budget.currency, cents(budget.allocated_amount - approved)


def published_score(connection, project):
    evaluations = execute(connection, """
        SELECT a.id, e.score, e.published_at FROM public.applications a
        JOIN public.application_evaluations e ON e.application_id = a.id WHERE a.project_id = :p
    """, p=project).all()
    published_by_application = defaultdict(list)
    for application, score, released in evaluations:
        if released is not None:
            published_by_application[application].append(score)
    means = [sum(scores) / len(scores) for scores in published_by_application.values()]
    return cents(sum(means) / len(means)) if means else None


def test_named_fixtures_match_the_views_and_independent_arithmetic(seeded):
    engine, manifest = seeded
    known_balances = {
        "fan_out": ("TRY", Decimal("42.25")),
        "empty_progress": (None, None),
        "expense_free_budget": ("TRY", Decimal("125.00")),
        "fully_consumed_budget": ("TRY", Decimal("0.00")),
        "zero_allocation": ("TRY", Decimal("0.00")),
    }
    with engine.connect() as connection:
        for name, known in known_balances.items():
            project = fixture_id(connection, manifest, name, "project_id")
            actual = canonical_reports(connection, project)
            currency, balance = remaining_budget(connection, project)
            assert (currency, balance) == known
            assert actual == {
                "progress": eligible_progress(connection, project), "remaining_budget": balance,
                "published_score": published_score(connection, project),
            }
            if name == "fan_out":
                assert actual["progress"] == Decimal("25.00") and actual["published_score"] == Decimal("85.00")
            if name == "empty_progress":
                assert actual["progress"] == Decimal("0.00") and actual["published_score"] is None
            record("RESULT", fixture=name, project_id=project, currency=currency, values=actual)


def test_missing_and_null_projects_return_null(seeded):
    engine, _ = seeded
    with engine.connect() as connection:
        missing = execute(connection, "SELECT max(id) + 1 FROM public.projects").scalar_one()
        for project in (None, missing):
            result = canonical_reports(connection, project)
            assert result == {"progress": None, "remaining_budget": None, "published_score": None}
            record("RESULT", fixture="null_project" if project is None else "missing_project", values=result)


def test_progress_ignores_terminal_exclusions_and_preserves_rounding(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "empty_progress", "project_id")
        for state in ("cancelled", "archived"):
            task = add_task(connection, project)
            execute(connection, "UPDATE public.tasks SET status = :state WHERE id = :t", state=state, t=task)
        assert canonical_reports(connection, project)["progress"] == Decimal("0.00")
        tasks = [add_task(connection, project) for _ in range(3)]
        for task, expected in zip(tasks, ("33.33", "66.67", "100.00"), strict=True):
            execute(connection, "UPDATE public.tasks SET status = 'done', completed_at = clock_timestamp() WHERE id = :t",
                    t=task)
            result = canonical_reports(connection, project)["progress"]
            assert result == eligible_progress(connection, project) == Decimal(expected)
        record("RESULT", fixture="complete_progress", progress=result, excluded_tasks=2)


def test_budget_pending_rejected_cancellation_and_currency_isolation(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        fan = fixture_id(connection, manifest, "fan_out", "project_id")
        project = fixture_id(connection, manifest, "empty_progress", "project_id")
        requester = leader(connection, project)
        coordinator = account_with_role(connection, "coordinator")
        budget = execute(connection, """
            INSERT INTO public.budgets (project_id, allocated_amount, currency)
            VALUES (:p, 30.00, 'EUR') RETURNING id
        """, p=project).scalar_one()
        approved = add_expense(connection, budget, requester, Decimal("1.25"))
        add_expense(connection, budget, requester, Decimal("12.00"))
        rejected = add_expense(connection, budget, requester, Decimal("19.00"))
        execute(connection, """
            UPDATE public.expenses SET status = 'rejected', decided_by = :actor, decided_at = :later WHERE id = :e
        """, actor=coordinator, later=LATER, e=rejected)
        assert canonical_reports(connection, project)["remaining_budget"] == Decimal("30.00")
        approve(connection, approved, coordinator)
        after_approval = canonical_reports(connection, project)["remaining_budget"]
        assert remaining_budget(connection, project) == ("EUR", after_approval)
        assert after_approval == Decimal("28.75")
        execute(connection, "UPDATE public.expenses SET status = 'cancelled' WHERE id = :e", e=approved)
        after_cancellation = canonical_reports(connection, project)["remaining_budget"]
        assert after_cancellation == Decimal("30.00")
        assert execute(connection, "SELECT decided_by, decided_at FROM public.expenses WHERE id = :e",
                       e=approved).one() == (coordinator, LATER)
        assert canonical_reports(connection, fan)["remaining_budget"] == Decimal("42.25")
        record("RESULT", fixture="currency_and_cancellation", eur_approved=after_approval,
               eur_cancelled=after_cancellation, try_unchanged=Decimal("42.25"))


def test_evaluation_empty_draft_only_and_published_mean_boundaries(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        lookup = manifest["fixtures"]["application_without_evaluations"]["lookups"]["application_id"]
        application, project = execute(connection, """
            SELECT a.id, p.id FROM public.applications a JOIN public.projects p ON p.id = a.project_id
            WHERE p.title = :title
        """, title=lookup["project_title"]).one()
        assert canonical_reports(connection, project)["published_score"] is None
        draft, first, second = execute(connection, """
            SELECT u.id FROM public.users u JOIN public.user_roles ur ON ur.user_id = u.id
            JOIN public.roles r ON r.id = ur.role_id WHERE r.code = 'evaluator' ORDER BY u.email LIMIT 3
        """).scalars().all()
        for evaluator, score, publish, expected in (
            (draft, Decimal("90.00"), False, None),
            (first, Decimal("100.00"), True, Decimal("100.00")),
            (second, Decimal("0.01"), True, Decimal("50.01")),
        ):
            execute(connection, """
                INSERT INTO public.application_evaluations (application_id, evaluator_id, score, published_at)
                VALUES (:a, :u, :score, CASE WHEN :publish THEN statement_timestamp() END)
            """, a=application, u=evaluator, score=score, publish=publish)
            assert canonical_reports(connection, project)["published_score"] == published_score(connection, project) == expected
        rounded = canonical_reports(connection, project)["published_score"]
        execute(connection, """
            UPDATE public.application_evaluations SET score = 0.00
            WHERE application_id = :a AND evaluator_id IN (:first, :second)
        """, a=application, first=first, second=second)
        lower = canonical_reports(connection, project)["published_score"]
        assert lower == published_score(connection, project) == Decimal("0.00")
        record("RESULT", fixture="evaluation_boundaries", draft_only=None, minimum=lower,
               maximum=Decimal("100.00"), rounded_published_mean=rounded)
