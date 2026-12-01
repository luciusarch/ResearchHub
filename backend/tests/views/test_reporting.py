from collections import Counter
from datetime import timedelta
from decimal import Decimal

from integrity.fixtures import LATER, add_advisor, add_member, add_opportunity, add_project, add_task
from procedures.fixtures import account_with_role, execute, fixture_id, leader

from .fixtures import record, report_row

OPEN_TASKS = ("todo", "in_progress", "review")


def test_smoke_row_grains_and_fan_out(seeded):
    engine, manifest = seeded
    with engine.connect() as connection:
        fan = fixture_id(connection, manifest, "fan_out", "project_id")
        empty = fixture_id(connection, manifest, "empty_progress", "project_id")
        budget = fixture_id(connection, manifest, "fan_out", "budget_id")
        student = fixture_id(connection, manifest, "student_without_skills", "user_id")
        opportunity = fixture_id(connection, manifest, "application_ready", "opportunity_id")
        advisor = execute(connection, """
            SELECT advisor_id FROM public.project_advisors WHERE project_id = :p AND ended_at IS NULL
        """, p=fan).scalar_one()
        students = execute(connection, """
            SELECT u.id FROM public.users u JOIN public.user_roles ur ON ur.user_id = u.id
            JOIN public.roles r ON r.id = ur.role_id WHERE r.code = 'student' AND u.is_active
        """).scalars().all()
        skills = Counter(execute(connection, "SELECT user_id FROM public.user_skills").scalars())
        opportunities = execute(connection, """
            SELECT id FROM public.opportunities WHERE status = 'open'
              AND statement_timestamp() >= opens_at AND statement_timestamp() < closes_at
        """).scalars().all()
        members = execute(connection, """
            SELECT project_id, user_id FROM public.project_members WHERE ended_at IS NULL
        """).all()
        advisors = set(execute(connection, """
            SELECT advisor_id FROM public.project_advisors WHERE ended_at IS NULL
        """).scalars())
        projects = execute(connection, "SELECT count(*) FROM public.projects").scalar_one()
        budgets = execute(connection, "SELECT count(*) FROM public.budgets").scalar_one()
        contracts = {
            "v_project_progress": (("project_id",), projects),
            "v_student_skills": (("user_id", "skill_id"), sum(max(skills[s], 1) for s in students)),
            "v_team_workload": (("project_id", "user_id"), len(members)),
            "v_active_opportunities": (("opportunity_id",), len(opportunities)),
            "v_mentor_workload": (("advisor_id",), len(advisors)),
            "v_project_budget_summary": (("project_id",), budgets),
            "v_project_success_stats": (("project_id",), projects),
            "v_masked_student_profiles": (("user_id",), len(students)),
        }
        counts = {}
        for view, (grain, expected) in contracts.items():
            rows = execute(connection, f"SELECT * FROM public.{view}").mappings().all()
            assert len(rows) == len({tuple(row[key] for key in grain) for row in rows}) == expected
            counts[view] = len(rows)

        progress = report_row(connection, "v_project_progress", project_id=fan)
        empty_progress = report_row(connection, "v_project_progress", project_id=empty)
        empty_success = report_row(connection, "v_project_success_stats", project_id=empty)
        finance = report_row(connection, "v_project_budget_summary", project_id=fan)
        success = report_row(connection, "v_project_success_stats", project_id=fan)
        workload = [dict(row) for row in execute(connection, """
            SELECT * FROM public.v_team_workload WHERE project_id = :p ORDER BY user_id
        """, p=fan).mappings()]
        task_rows = execute(connection, """
            SELECT status, assignee_id FROM public.tasks WHERE project_id = :p
        """, p=fan).all()
        spent = execute(connection, """
            SELECT status, amount FROM public.expenses WHERE budget_id = :b
        """, b=budget).all()
        application_rows = execute(connection, """
            SELECT id, status FROM public.applications WHERE project_id = :p
        """, p=fan).all()
        scores = execute(connection, """
            SELECT score, published_at FROM public.application_evaluations WHERE application_id = :a
        """, a=application_rows[0].id).all()

        assert len(task_rows) == 6 and {row.status for row in task_rows} == {*OPEN_TASKS, "done", "cancelled", "archived"}
        assert progress == {
            "project_id": fan, "eligible_count": 4, "done_count": 1, "progress_pct": Decimal("25.00"),
        }
        assert empty_progress == {
            "project_id": empty, "eligible_count": 0, "done_count": 0, "progress_pct": Decimal("0.00"),
        }
        assert report_row(connection, "v_project_budget_summary", project_id=empty) is None
        assert empty_success == {
            "project_id": empty, "application_count": 0, "accepted_count": 0, "published_avg_score": None,
        }
        assert len(spent) == 5
        approved = sum(amount for state, amount in spent if state == "approved")
        pending = sum(amount for state, amount in spent if state == "pending")
        assert finance == {
            "project_id": fan, "currency": "TRY", "allocated_amount": Decimal("100.00"),
            "approved_amount": approved, "pending_amount": pending,
            "remaining_amount": Decimal("42.25"), "utilization_pct": Decimal("57.75"),
        }
        assert approved == Decimal("57.75") and pending == Decimal("80.00")
        published = [score for score, published_at in scores if published_at is not None]
        assert len(scores) == 3 and len(published) == 2
        assert sum(published) / len(published) == Decimal("85.00")
        assert len(application_rows) == 1 and application_rows[0].status == "accepted"
        assert success == {
            "project_id": fan, "application_count": 1, "accepted_count": 1, "published_avg_score": Decimal("85.00"),
        }
        assert len(workload) == 3
        assert {row["user_id"] for row in workload} == {user for project, user in members if project == fan}
        for row in workload:
            assigned = [task.status for task in task_rows if task.assignee_id == row["user_id"]]
            assert row["open_count"] == sum(state in OPEN_TASKS for state in assigned)
            assert row["done_count"] == assigned.count("done")

        skills_report = report_row(connection, "v_student_skills", user_id=student)
        assert skills_report == {"user_id": student, "skill_id": None, "skill_label": None, "proficiency": None}
        masked_report = report_row(connection, "v_masked_student_profiles", user_id=student)
        student_email = manifest["fixtures"]["student_without_skills"]["lookups"]["user_id"]["email"]
        assert masked_report["masked_email"] == student_email[0] + "***" and masked_report["masked_phone"] is None
        opportunity_report = report_row(connection, "v_active_opportunities", opportunity_id=opportunity)
        assert opportunity_report is not None and opportunity in opportunities
        mentor_report = report_row(connection, "v_mentor_workload", advisor_id=advisor)
        assert mentor_report["active_project_count"] > 0 and mentor_report["upcoming_session_count"] > 0

    record("COUNTS", profile="smoke", seed=42, views=counts)
    record("VIEW", fixture="fan_out", tasks=len(task_rows), evaluations=len(scores), published_evaluations=len(published),
           active_members=len(workload), progress=progress, budget=finance, success=success, workload=workload,
           mentor=mentor_report)
    record("VIEW", fixture="empty_progress", progress=empty_progress, success=empty_success, budget=None)
    record("VIEW", fixture="student_without_skills", skills=skills_report, masked_profile=masked_report)
    record("VIEW", fixture="application_ready", opportunity=opportunity_report)


def test_progress_empty_eligible_sets_and_exact_rounding(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        project = fixture_id(connection, manifest, "empty_progress", "project_id")
        for state in ("cancelled", "archived"):
            task = add_task(connection, project)
            execute(connection, "UPDATE public.tasks SET status = :s WHERE id = :t", s=state, t=task)
        assert report_row(connection, "v_project_progress", project_id=project)["progress_pct"] == Decimal("0.00")
        open_tasks = [add_task(connection, project) for _ in range(3)]
        for task, expected in zip(open_tasks, ("33.33", "66.67", "100.00"), strict=True):
            execute(connection, """
                UPDATE public.tasks SET status = 'done', completed_at = clock_timestamp() WHERE id = :t
            """, t=task)
            result = report_row(connection, "v_project_progress", project_id=project)
            assert result["eligible_count"] == 3 and result["progress_pct"] == Decimal(expected)
            assert result["progress_pct"].as_tuple().exponent == -2


def test_student_roles_actual_skills_inactive_and_canonical_redaction(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        no_skills = fixture_id(connection, manifest, "masking_profile", "user_id")
        student_with_skills = execute(connection, """
            SELECT u.id FROM public.users u JOIN public.user_roles ur ON ur.user_id = u.id
            JOIN public.roles r ON r.id = ur.role_id WHERE r.code = 'student'
              AND EXISTS (SELECT 1 FROM public.user_skills us WHERE us.user_id = u.id)
            ORDER BY u.email LIMIT 1
        """).scalar_one()
        for student in (no_skills, student_with_skills):
            execute(connection, """
                INSERT INTO public.user_roles (user_id, role_id)
                SELECT :u, id FROM public.roles WHERE code IN ('advisor', 'evaluator')
            """, u=student)
        assert report_row(connection, "v_student_skills", user_id=no_skills) == {
            "user_id": no_skills, "skill_id": None, "skill_label": None, "proficiency": None,
        }
        actual = execute(connection, """
            SELECT skill_id, skill_label, proficiency FROM public.v_student_skills
            WHERE user_id = :u ORDER BY skill_id
        """, u=student_with_skills).all()
        expected = execute(connection, """
            SELECT s.id, s.label, us.proficiency FROM public.user_skills us
            JOIN public.skills s ON s.id = us.skill_id WHERE us.user_id = :u ORDER BY s.id
        """, u=student_with_skills).all()
        assert actual == expected and len(expected) > 1

        contact = execute(connection, """
            UPDATE public.users SET phone = '+90 555 000 0000' WHERE id = :u
            RETURNING email, phone, display_name
        """, u=student_with_skills).one()
        masked = report_row(connection, "v_masked_student_profiles", user_id=student_with_skills)
        assert masked == {"user_id": student_with_skills, "display_name": contact.display_name,
                          "masked_email": contact.email[0] + "***", "masked_phone": "***"}
        assert contact.email not in masked.values() and contact.phone not in masked.values()
        assert report_row(connection, "v_masked_student_profiles", user_id=no_skills)["masked_phone"] is None
        outsider = account_with_role(connection, "coordinator")
        execute(connection, "UPDATE public.users SET is_active = false WHERE id = :u", u=student_with_skills)
        for user in (outsider, student_with_skills):
            assert report_row(connection, "v_student_skills", user_id=user) is None
            assert report_row(connection, "v_masked_student_profiles", user_id=user) is None


def test_workload_scopes_tasks_by_project_and_skips_historical_members(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        fan = fixture_id(connection, manifest, "fan_out", "project_id")
        empty = fixture_id(connection, manifest, "empty_progress", "project_id")
        member = leader(connection, fan)
        archived_member = fixture_id(connection, manifest, "student_without_skills", "user_id")
        add_member(connection, empty, member)
        add_member(connection, empty, archived_member)
        assert report_row(connection, "v_team_workload", project_id=empty, user_id=member) == {
            "project_id": empty, "user_id": member, "open_count": 0, "done_count": 0,
        }
        before = report_row(connection, "v_team_workload", project_id=fan, user_id=member)
        add_task(connection, empty, assignee=member)
        for state in ("cancelled", "archived"):
            task = add_task(connection, empty, assignee=member)
            execute(connection, "UPDATE public.tasks SET status = :s WHERE id = :t", s=state, t=task)
        historical_task = add_task(connection, empty, assignee=archived_member)
        execute(connection, """
            UPDATE public.tasks SET status = 'done', completed_at = clock_timestamp() WHERE id = :t
        """, t=historical_task)
        execute(connection, """
            UPDATE public.project_members SET ended_at = clock_timestamp()
            WHERE project_id = :p AND user_id = :u
        """, p=empty, u=archived_member)
        assert report_row(connection, "v_team_workload", project_id=empty, user_id=archived_member) is None
        assert report_row(connection, "v_team_workload", project_id=fan, user_id=member) == before
        assert report_row(connection, "v_team_workload", project_id=empty, user_id=member) == {
            "project_id": empty, "user_id": member, "open_count": 1, "done_count": 0,
        }


def test_active_opportunities_respect_status_and_statement_time_boundaries(seeded):
    engine, _ = seeded
    with engine.begin() as connection:
        owner = account_with_role(connection, "coordinator")
        now = execute(connection, "SELECT statement_timestamp()").scalar_one()
        active = add_opportunity(connection, owner)
        draft = add_opportunity(connection, owner, state="draft")
        closed = add_opportunity(connection, owner)
        execute(connection, "UPDATE public.opportunities SET status = 'closed' WHERE id = :o", o=closed)
        future = add_opportunity(connection, owner, opens=now + timedelta(days=1), closes=now + timedelta(days=2))
        expired = add_opportunity(connection, owner, opens=now - timedelta(days=2), closes=now - timedelta(days=1))
        assert report_row(connection, "v_active_opportunities", opportunity_id=active) is not None
        for excluded in (draft, closed, future, expired):
            assert report_row(connection, "v_active_opportunities", opportunity_id=excluded) is None

        execute(connection, "UPDATE public.opportunities SET title = 'RH-007 exact open' WHERE id = :o", o=active)
        upper = add_opportunity(connection, owner)
        execute(connection, "UPDATE public.opportunities SET title = 'RH-007 exact close' WHERE id = :o", o=upper)
        # One command gives the writes and the reads exactly the same statement timestamp.
        connection.exec_driver_sql("""
            DO $test$
            DECLARE
              boundary timestamptz := statement_timestamp();
              opening_id bigint;
              closing_id bigint;
            BEGIN
              IF boundary <= transaction_timestamp() THEN
                RAISE EXCEPTION 'Fixture needs statement time after transaction start';
              END IF;
              UPDATE public.opportunities SET opens_at = boundary, closes_at = boundary + interval '1 day'
                WHERE title = 'RH-007 exact open' RETURNING id INTO STRICT opening_id;
              UPDATE public.opportunities SET opens_at = boundary - interval '1 day', closes_at = boundary
                WHERE title = 'RH-007 exact close' RETURNING id INTO STRICT closing_id;
              IF NOT EXISTS (SELECT 1 FROM public.v_active_opportunities WHERE opportunity_id = opening_id)
                 OR EXISTS (SELECT 1 FROM public.v_active_opportunities WHERE opportunity_id = closing_id) THEN
                RAISE EXCEPTION 'Opening must be inclusive and closing exclusive at statement time';
              END IF;
            END
            $test$
        """)


def add_session(connection, project, advisor, day_offset, status="scheduled"):
    when = execute(connection, "SELECT statement_timestamp()").scalar_one() + timedelta(days=day_offset)
    session = execute(connection, """
        INSERT INTO public.mentor_sessions (project_id, advisor_id, scheduled_at, status)
        VALUES (:p, :a, :scheduled, 'scheduled') RETURNING id
    """, p=project, a=advisor, scheduled=when).scalar_one()
    if status != "scheduled":
        execute(connection, "UPDATE public.mentor_sessions SET status = :s WHERE id = :id", s=status, id=session)


def test_mentor_independent_counts_upcoming_sessions_and_active_assignments(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        fan = fixture_id(connection, manifest, "fan_out", "project_id")
        empty = fixture_id(connection, manifest, "empty_progress", "project_id")
        no_sessions = fixture_id(connection, manifest, "advisor_without_sessions", "advisor_id")
        fan_advisor = execute(connection, """
            SELECT advisor_id FROM public.project_advisors WHERE project_id = :p AND ended_at IS NULL
        """, p=fan).scalar_one()
        assert report_row(connection, "v_mentor_workload", advisor_id=no_sessions) is None
        add_advisor(connection, empty, no_sessions)
        assert report_row(connection, "v_mentor_workload", advisor_id=no_sessions) == {
            "advisor_id": no_sessions, "active_project_count": 1, "upcoming_session_count": 0,
        }

        add_advisor(connection, empty, fan_advisor)
        for offset, status in ((1, "scheduled"), (2, "scheduled"), (-1, "scheduled"),
                               (3, "completed"), (4, "cancelled")):
            add_session(connection, empty, fan_advisor, offset, status)
        history = add_project(connection, leader(connection, empty))
        add_advisor(connection, history, fan_advisor, ended=LATER)
        active_projects = execute(connection, """
            SELECT project_id FROM public.project_advisors WHERE advisor_id = :a AND ended_at IS NULL
        """, a=fan_advisor).scalars().all()
        now = execute(connection, "SELECT clock_timestamp()").scalar_one()
        sessions = execute(connection, """
            SELECT project_id, status, scheduled_at FROM public.mentor_sessions WHERE advisor_id = :a
        """, a=fan_advisor).all()
        upcoming = sum(project in active_projects and status == "scheduled" and when > now
                       for project, status, when in sessions)
        assert history not in active_projects and len(active_projects) > 1 and upcoming >= 3
        assert report_row(connection, "v_mentor_workload", advisor_id=fan_advisor) == {
            "advisor_id": fan_advisor, "active_project_count": len(active_projects), "upcoming_session_count": upcoming,
        }
