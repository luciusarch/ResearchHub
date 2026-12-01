from decimal import Decimal

import pytest

from procedures.fixtures import PROJECT_INPUTS, approval_fixture, call, execute, fixture_id, leader

from .fixtures import record, report_row


@pytest.mark.parametrize("commit", [True, False], ids=["commit", "rollback"])
def test_five_procedures_change_views_automatically_at_commit_and_restore_on_rollback(seeded, commit):
    engine, manifest = seeded
    with engine.connect() as connection:
        fan = fixture_id(connection, manifest, "fan_out", "project_id")
        application_project = fixture_id(connection, manifest, "application_ready", "project_id")
        candidate = fixture_id(connection, manifest, "spare_team", "candidate_id")
        task = fixture_id(connection, manifest, "task_update", "task_id")
        assignee = execute(connection, "SELECT assignee_id FROM public.tasks WHERE id = :t", t=task).scalar_one()
        application_leader = leader(connection, application_project)
        finance = approval_fixture(connection, manifest)

    def snapshot(connection):
        new_project = execute(connection, """
            SELECT id FROM public.projects WHERE title = :title
        """, title=PROJECT_INPUTS["title"]).scalar_one_or_none()
        return {
            "new_project_progress": report_row(connection, "v_project_progress", project_id=new_project),
            "application": report_row(connection, "v_project_success_stats", project_id=application_project),
            "new_member": report_row(connection, "v_team_workload", project_id=application_project, user_id=candidate),
            "task_project": report_row(connection, "v_project_progress", project_id=fan),
            "task_assignee": report_row(connection, "v_team_workload", project_id=fan, user_id=assignee),
            "budget": report_row(connection, "v_project_budget_summary", project_id=fan),
        }

    with engine.connect() as observer, engine.connect() as writer:
        with observer.begin():
            before = snapshot(observer)
            observer_pid = execute(observer, "SELECT pg_backend_pid()").scalar_one()
        with writer.begin() as transaction:
            assert execute(writer, "SELECT pg_backend_pid()").scalar_one() != observer_pid
            project = call(writer, "sp_create_project", candidate, **PROJECT_INPUTS)["project_id"]
            call(writer, "sp_submit_application", application_leader, project_id=application_project)
            call(writer, "sp_add_project_member", application_leader, project_id=application_project, candidate_id=candidate)
            call(writer, "sp_update_task_status", assignee, task_id=task, expected_status="todo", new_status="done")
            expense = call(writer, "sp_approve_expense", finance["actor"], expense_id=finance["expense"])
            assert expense == {"expense_status": "approved", "remaining_amount": Decimal("22.25")}
            updated = snapshot(writer)
            with observer.begin():
                assert snapshot(observer) == before
            if not commit:
                transaction.rollback()
        with observer.begin():
            final = snapshot(observer)
            assert final == (updated if commit else before)

    assert before["new_project_progress"] is None and before["new_member"] is None
    assert updated["new_project_progress"] == {
        "project_id": project, "eligible_count": 0, "done_count": 0, "progress_pct": Decimal("0.00"),
    }
    assert before["application"]["application_count"] == 0
    assert updated["application"] == {
        "project_id": application_project, "application_count": 1, "accepted_count": 0, "published_avg_score": None,
    }
    assert updated["new_member"] == {
        "project_id": application_project, "user_id": candidate, "open_count": 0, "done_count": 0,
    }
    assert before["task_project"]["progress_pct"] == Decimal("25.00")
    assert updated["task_project"] == {
        "project_id": fan, "eligible_count": 4, "done_count": 2, "progress_pct": Decimal("50.00"),
    }
    assert updated["task_assignee"]["open_count"] == before["task_assignee"]["open_count"] - 1
    assert updated["task_assignee"]["done_count"] == before["task_assignee"]["done_count"] + 1
    assert before["budget"]["approved_amount"] == Decimal("57.75")
    assert updated["budget"]["approved_amount"] == Decimal("77.75")
    assert updated["budget"]["remaining_amount"] == Decimal("22.25")
    record("DYNAMIC", outcome="commit" if commit else "rollback", before=before, inside=updated, final=final)
