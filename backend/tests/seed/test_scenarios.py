from decimal import Decimal

import sqlalchemy as sa

from .support import smoke_dataset


def test_smoke_covers_project_work_and_finance_boundaries(migrated_db):
    dataset = smoke_dataset(migrated_db)
    migrated_db.run(dataset)
    with migrated_db.engine.connect() as connection:
        cases = connection.execute(sa.text("""
            WITH teams AS (
                SELECT p.id, COALESCE(o.max_team_size, p.independent_team_limit) AS capacity,
                       (SELECT count(*) FROM project_members m
                         WHERE m.project_id = p.id AND m.ended_at IS NULL) AS active,
                       (SELECT count(*) FROM project_members m
                         WHERE m.project_id = p.id AND m.ended_at IS NULL
                           AND m.member_role = 'leader') AS leaders
                  FROM projects p LEFT JOIN opportunities o ON o.id = p.opportunity_id
            ), allocations AS (
                SELECT b.id, b.allocated_amount, count(e.id) AS expenses,
                       COALESCE(sum(e.amount) FILTER (WHERE e.status = 'approved'), 0) AS used
                  FROM budgets b LEFT JOIN expenses e ON e.budget_id = b.id
                 GROUP BY b.id
            )
            SELECT
                (SELECT bool_and(active <= capacity) FROM teams) AS within_capacity,
                (SELECT bool_or(active = capacity) FROM teams) AS has_full_team,
                (SELECT bool_or(active < capacity) FROM teams) AS has_spare_capacity,
                (SELECT bool_and((p.status = 'archived' OR t.leaders = 1) AND t.leaders <= 1)
                   FROM teams t JOIN projects p ON p.id = t.id) AS valid_leaders,
                EXISTS (SELECT 1 FROM project_members WHERE ended_at IS NOT NULL) AS former_member,
                EXISTS (SELECT 1 FROM project_advisors WHERE ended_at IS NOT NULL) AS former_advisor,
                EXISTS (SELECT 1 FROM project_advisors a WHERE NOT EXISTS (
                    SELECT 1 FROM mentor_sessions s WHERE (s.project_id, s.advisor_id)
                        = (a.project_id, a.advisor_id))) AS advisor_without_sessions,
                EXISTS (SELECT 1 FROM users u WHERE NOT EXISTS (
                    SELECT 1 FROM user_skills s WHERE s.user_id = u.id)) AS user_without_skills,
                EXISTS (SELECT 1 FROM projects p WHERE NOT EXISTS (
                    SELECT 1 FROM budgets b WHERE b.project_id = p.id)
                    AND NOT EXISTS (SELECT 1 FROM tasks t WHERE t.project_id = p.id)) AS empty_project,
                EXISTS (SELECT 1 FROM allocations WHERE allocated_amount = 0) AS zero_budget,
                EXISTS (SELECT 1 FROM allocations WHERE expenses = 0) AS unused_budget,
                EXISTS (SELECT 1 FROM allocations WHERE allocated_amount > 0
                        AND used = allocated_amount) AS consumed_budget,
                (SELECT bool_and(used <= allocated_amount) FROM allocations) AS covers_expenses,
                EXISTS (SELECT 1 FROM expenses WHERE status = 'cancelled'
                        AND decided_by IS NOT NULL) AS cancelled_approval_history,
                NOT EXISTS (SELECT 1 FROM tasks t
                    LEFT JOIN project_members m
                    ON (t.project_id, t.assignee_id) = (m.project_id, m.user_id)
                    WHERE t.status IN ('todo', 'in_progress', 'review') AND t.assignee_id IS NOT NULL
                      AND (m.user_id IS NULL OR m.ended_at IS NOT NULL)) AS valid_task_assignments,
                NOT EXISTS (SELECT 1 FROM mentor_sessions s LEFT JOIN project_advisors a
                    ON (s.project_id, s.advisor_id) = (a.project_id, a.advisor_id)
                    WHERE s.status = 'scheduled' AND (a.advisor_id IS NULL OR a.ended_at IS NOT NULL))
                    AS valid_advisor_assignments
        """)).mappings().one()
        assert all(cases.values()), dict(cases)
        for table, expected in {
            "projects": {"planning", "active", "completed", "archived"},
            "tasks": {"todo", "in_progress", "review", "done", "cancelled", "archived"},
            "expenses": {"pending", "approved", "cancelled", "rejected"},
            "mentor_sessions": {"scheduled", "completed", "cancelled"},
        }.items():
            assert set(connection.scalars(sa.text(f"SELECT DISTINCT status FROM {table}"))) == expected


def test_live_admission_then_and_historical_opportunity_states(migrated_db):
    dataset = smoke_dataset(migrated_db)
    migrated_db.run(dataset)
    with migrated_db.engine.connect() as connection:
        result = connection.execute(sa.text("""
            SELECT a.status, a.submitted_at, o.status AS opportunity_status,
                   o.opens_at, o.closes_at, p.opportunity_id = a.opportunity_id AS scope_matches,
                   (SELECT count(*) FROM application_evaluations e WHERE e.application_id = a.id)
                       AS evaluation_count
              FROM applications a JOIN opportunities o ON o.id = a.opportunity_id
              JOIN projects p ON p.id = a.project_id
             ORDER BY a.id
        """)).mappings().all()
        assert {row["status"] for row in result} == {
            "submitted", "under_review", "accepted", "rejected", "withdrawn",
        }
        for row in result:
            assert row["scope_matches"]
            assert row["opens_at"] <= row["submitted_at"] < row["closes_at"]
            assert row["submitted_at"] == dataset.reference_time
        assert any(row["opportunity_status"] == "closed" for row in result)
        assert any(row["evaluation_count"] > 1 for row in result)
        assert any(row["evaluation_count"] == 0 for row in result)
        assert connection.scalar(sa.text("""
            SELECT EXISTS (
               SELECT 1 FROM projects p JOIN opportunities o ON o.id = p.opportunity_id
                WHERE o.status = 'open' AND clock_timestamp() >= o.opens_at
                  AND clock_timestamp() < o.closes_at
                  AND NOT EXISTS (SELECT 1 FROM applications a WHERE a.project_id = p.id)
            )
        """))


def test_named_fanout_uses_separate_aggregate_scopes(migrated_db):
    dataset = smoke_dataset(migrated_db)
    migrated_db.run(dataset)
    # Fixture logical ID 2 is resolved to a stable project title before querying actual IDs.
    project = dataset.final_rows()["projects"][1]
    with migrated_db.engine.connect() as connection:
        actual = connection.execute(sa.text("""
            SELECT
                (SELECT count(*) FROM tasks WHERE project_id = p.id) AS tasks,
                (SELECT count(*) FROM tasks WHERE project_id = p.id AND status = 'done') AS done,
                (SELECT count(*) FROM tasks WHERE project_id = p.id
                   AND status IN ('todo', 'in_progress', 'review', 'done')) AS progress_scope,
                (SELECT count(*) FROM milestones WHERE project_id = p.id) AS milestones,
                (SELECT count(*) FROM research_resources WHERE project_id = p.id) AS resources,
                (SELECT count(*) FROM project_members WHERE project_id = p.id
                  AND ended_at IS NULL) AS active_members,
                b.currency, b.allocated_amount,
                (SELECT sum(amount) FROM expenses WHERE budget_id = b.id AND status = 'approved')
                    AS approved_amount,
                (SELECT avg(e.score) FROM application_evaluations e
                   JOIN applications a ON a.id = e.application_id WHERE a.project_id = p.id
                    AND e.published_at IS NOT NULL) AS published_score
              FROM projects p JOIN budgets b ON b.project_id = p.id
             WHERE p.title = :title
        """), {"title": project["title"]}).mappings().one()
        assert dict(actual) == {
            "tasks": 6, "done": 1, "progress_scope": 4, "milestones": 3, "resources": 3,
            "active_members": 3, "currency": "TRY", "allocated_amount": Decimal("100.00"),
            "approved_amount": Decimal("57.75"), "published_score": Decimal("85.00"),
        }
        assert actual["allocated_amount"] - actual["approved_amount"] == Decimal("42.25")
