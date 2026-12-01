from decimal import Decimal

import pytest
from sqlalchemy.exc import DBAPIError

from procedures.fixtures import approval_fixture, call, execute, fixture_id
from .conftest import actor


def test_fan_out_complete_under_partial_source_visibility(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.connect() as connection:
        project = fixture_id(connection, manifest, "fan_out", "project_id")
        budget_id = fixture_id(connection, manifest, "fan_out", "budget_id")
        outsider_project = fixture_id(connection, manifest, "cross_project_access", "outside_project_id")
        lead = fixture_id(connection, manifest, "cross_project_access", "user_id")
        student = execute(connection, """
            SELECT pm.user_id FROM public.project_members AS pm
            WHERE pm.project_id = :project AND pm.member_role = 'member' AND pm.ended_at IS NULL
              AND (SELECT count(*) FROM public.tasks AS t
                   WHERE t.project_id = pm.project_id AND t.assignee_id = pm.user_id) < 4
            ORDER BY pm.user_id LIMIT 1
        """, project=project).scalar_one()
        independent = execute(connection, """
            SELECT count(*) FILTER (WHERE t.status NOT IN ('cancelled', 'archived')),
                   count(*) FILTER (WHERE t.status = 'done')
            FROM public.tasks t WHERE project_id = :project
        """, project=project).one()
        assert independent == (4, 1)
        approved, pending = execute(connection, """
            SELECT sum(e.amount) FILTER (WHERE e.status = 'approved'),
                   sum(e.amount) FILTER (WHERE e.status = 'pending')
            FROM public.expenses e JOIN public.budgets b ON b.id = e.budget_id
            WHERE b.project_id = :project
        """, project=project).one()
        assert (approved, pending) == (Decimal("57.75"), Decimal("80.00"))
        assert execute(connection, """
            SELECT avg(e.score) FROM public.application_evaluations e
            JOIN public.applications a ON a.id = e.application_id
            WHERE a.project_id = :project AND e.published_at IS NOT NULL
        """, project=project).scalar_one() == Decimal("85.00")

    with engine.begin() as connection:
        actor(connection, student)
        visible = execute(connection, "SELECT count(*) FROM public.tasks WHERE project_id = :id", id=project).scalar_one()
        assert visible < 4
        progress = execute(connection, """
            SELECT eligible_count, done_count, progress_pct FROM public.v_project_progress WHERE project_id = :id
        """, id=project).one()
        assert progress == (4, 1, Decimal("25.00"))
        assert execute(connection, "SELECT public.fn_calculate_project_progress(:id)", id=project).scalar_one() == progress[2]
        workload = execute(connection, "SELECT count(*) FROM public.v_team_workload WHERE project_id = :id", id=project)
        assert workload.scalar_one() == 3
        assert execute(connection, "SELECT public.fn_get_remaining_budget(:id)", id=project).scalar_one() is None
        assert execute(connection, "SELECT public.fn_calculate_project_eval_score(:id)", id=project).scalar_one() is None
        print(f"REPORT effective=rh_app actor={student} project={project} direct_task_rows={visible} full_progress={tuple(progress)}")

    # Transfer leadership to a member who did not submit the fixture expenses.
    # The original financial rows, counts and totals stay intact.
    with engine.begin() as connection:
        execute(connection, """
            UPDATE public.project_members SET member_role = 'member'
            WHERE project_id = :project AND user_id = :lead
        """, project=project, lead=lead)
        execute(connection, """
            UPDATE public.project_members SET member_role = 'leader'
            WHERE project_id = :project AND user_id = :lead
        """, project=project, lead=student)
    lead = student
    with engine.begin() as connection:
        actor(connection, lead)
        seen_expenses = execute(connection, "SELECT count(*) FROM public.expenses WHERE budget_id = :id", id=budget_id).scalar_one()
        assert seen_expenses == 0
        budget = execute(connection, """
            SELECT currency, allocated_amount, approved_amount, pending_amount, remaining_amount
            FROM public.v_project_budget_summary WHERE project_id = :id
        """, id=project).one()
        assert budget == ("TRY", Decimal("100.00"), approved, pending, Decimal("42.25"))
        success = execute(connection, """
            SELECT application_count, accepted_count, published_avg_score
            FROM public.v_project_success_stats WHERE project_id = :id
        """, id=project).one()
        assert success == (1, 1, Decimal("85.00"))
        assert execute(connection, "SELECT public.fn_get_remaining_budget(:id)", id=project).scalar_one() == budget[4]
        assert execute(connection, "SELECT public.fn_calculate_project_eval_score(:id)", id=project).scalar_one() == success[2]
        for function in ("fn_calculate_project_progress", "fn_get_remaining_budget", "fn_calculate_project_eval_score"):
            assert execute(connection, f"SELECT public.{function}(:id)", id=outsider_project).scalar_one() is None
        with pytest.raises(DBAPIError) as failure, connection.begin_nested():
            connection.exec_driver_sql("SELECT email FROM public.users")
        assert failure.value.orig.sqlstate == "42501"
        # RH-010 opens only the masked projection, including the actor's own profile.
        assert execute(connection, """
            SELECT user_id FROM public.v_masked_student_profiles WHERE user_id = :id
        """, id=lead).scalar_one() == lead
        print(f"REPORT effective=rh_app actor={lead} project={project} direct_expenses={seen_expenses} budget={tuple(budget)} success={tuple(success)}")


def test_auxiliary_reports_and_observer_default_deny(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.connect() as connection:
        skillless = fixture_id(connection, manifest, "student_without_skills", "user_id")
        advisor = fixture_id(connection, manifest, "advisor_without_sessions", "advisor_id")
        empty = fixture_id(connection, manifest, "empty_progress", "project_id")
    with engine.begin() as connection:
        actor(connection, skillless)
        assert connection.exec_driver_sql("SELECT * FROM public.v_student_skills").all() == [(skillless, None, None, None)]
        assert connection.exec_driver_sql("SELECT count(*) FROM public.v_active_opportunities").scalar_one() > 0
        assert connection.exec_driver_sql("SELECT * FROM public.v_mentor_workload").all() == []
    with engine.begin() as connection:
        actor(connection, advisor)
        assert connection.exec_driver_sql("SELECT * FROM public.v_mentor_workload").all() == []
    with engine.begin() as connection:
        execute(connection, """
            INSERT INTO public.project_advisors (project_id, advisor_id, assigned_at)
            VALUES (:project, :advisor, statement_timestamp())
        """, project=empty, advisor=advisor)
    with engine.begin() as connection:
        actor(connection, advisor)
        assert connection.exec_driver_sql("SELECT * FROM public.v_mentor_workload").all() == [(advisor, 1, 0)]
    with engine.begin() as connection:
        actor(connection, None)
        for view in ("v_project_progress", "v_student_skills", "v_team_workload", "v_active_opportunities",
                     "v_mentor_workload", "v_project_budget_summary", "v_project_success_stats"):
            assert connection.exec_driver_sql(f"SELECT count(*) FROM public.{view}").scalar_one() == 0
    with engine.begin() as connection:
        actor(connection, skillless, role="rh_observer")
        assert connection.exec_driver_sql("SELECT count(*) FROM rh_observation.authorization_inventory").scalar_one() == 20
        for statement in ("SELECT id FROM public.projects", "SELECT * FROM public.v_project_progress",
                          "DELETE FROM public.projects", "CALL public.sp_submit_application(1, NULL)"):
            with pytest.raises(DBAPIError) as failure, connection.begin_nested():
                connection.exec_driver_sql(statement)
            assert failure.value.orig.sqlstate == "42501"


def test_budget_report_reads_own_command_and_reverts_on_rollback(authorization_dataset):
    engine, manifest = authorization_dataset
    with engine.connect() as connection:
        finance = approval_fixture(connection, manifest)
        project = fixture_id(connection, manifest, "fan_out", "project_id")
    with engine.connect() as connection:
        transaction = connection.begin()
        actor(connection, finance["actor"])
        call(connection, "sp_approve_expense", expense_id=finance["expense"])
        assert execute(connection, "SELECT public.fn_get_remaining_budget(:id)", id=project).scalar_one() == Decimal("22.25")
        transaction.rollback()
    with engine.begin() as connection:
        actor(connection, finance["actor"])
        assert execute(connection, "SELECT public.fn_get_remaining_budget(:id)", id=project).scalar_one() == Decimal("42.25")
        call(connection, "sp_approve_expense", expense_id=finance["expense"])
    with engine.begin() as connection:
        actor(connection, finance["actor"])
        assert execute(connection, """
            SELECT approved_amount, pending_amount, remaining_amount FROM public.v_project_budget_summary WHERE project_id = :id
        """, id=project).one() == (Decimal("77.75"), Decimal("60.00"), Decimal("22.25"))
        print(f"REPORT expense_commit actor={finance['actor']} project={project} approved=77.75 remaining=22.25 rollback=42.25")
