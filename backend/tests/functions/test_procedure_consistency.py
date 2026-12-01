from decimal import Decimal

import pytest

from procedures.fixtures import approval_fixture, call, execute, fixture_id, leader

from .fixtures import canonical_reports, record


@pytest.mark.parametrize("commit", [True, False], ids=["commit", "rollback"])
def test_procedure_writes_and_rollback_agree_with_both_views_and_functions(seeded, commit):
    engine, manifest = seeded
    with engine.connect() as connection:
        fan = fixture_id(connection, manifest, "fan_out", "project_id")
        task = fixture_id(connection, manifest, "task_update", "task_id")
        leader_id = leader(connection, fan)
        expense = approval_fixture(connection, manifest)

    with engine.connect() as observer, engine.connect() as writer:
        with observer.begin():
            before = canonical_reports(observer, fan)
            observer_pid = execute(observer, "SELECT pg_backend_pid()").scalar_one()
        with writer.begin() as transaction:
            assert execute(writer, "SELECT pg_backend_pid()").scalar_one() != observer_pid
            call(writer, "sp_update_task_status", leader_id, task_id=task, expected_status="todo", new_status="done")
            approval = call(writer, "sp_approve_expense", expense["actor"], expense_id=expense["expense"])
            assert approval["remaining_amount"] == Decimal("22.25")
            inside = canonical_reports(writer, fan)
            with observer.begin():
                assert canonical_reports(observer, fan) == before
            if not commit:
                transaction.rollback()
        with observer.begin():
            final = canonical_reports(observer, fan)
            assert final == (inside if commit else before)

    assert before == {"progress": Decimal("25.00"), "remaining_budget": Decimal("42.25"), "published_score": Decimal("85.00")}
    assert inside == {"progress": Decimal("50.00"), "remaining_budget": Decimal("22.25"), "published_score": Decimal("85.00")}
    record("DYNAMIC", outcome="commit" if commit else "rollback", before=before, inside=inside, final=final)
