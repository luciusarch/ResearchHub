from decimal import Decimal

import pytest

from app.auth.runtime import RuntimeIdentityError, check_identity
from app.benchmark.dataset import migrate
from integrity.fixtures import LATER, add_member, add_opportunity, add_project, execute
from .conftest import CONSENT, HEAD, account, actor
from .test_consent import change, events, rejects

GRANT = "SELECT rh_team.grant_recommendation_consent(1)"
WITHDRAW = "SELECT rh_team.withdraw_recommendation_consent()"
SCORE = """
    SELECT coverage_score, availability_score, interest_score, experience_score, total_score,
           total_gap, covered_slots, matched_skills
    FROM public.fn_calculate_team_compatibility(:project, :candidate)
"""
RANK = """
    SELECT user_id, total_score, explanation
    FROM public.fn_recommend_team_members(:project, :maximum)
"""


def score(connection, project, candidate):
    return execute(connection, SCORE, project=project, candidate=candidate).one_or_none()


def rank(connection, project, maximum=50):
    return execute(connection, RANK, project=project, maximum=maximum).all()


def preferences(db, user, hours=None, category=None, experience=None):
    with db.app.begin() as connection:
        actor(connection, user)
        execute(connection, "SELECT rh_team.update_recommendation_preferences(:hours, :category, :experience)",
                hours=hours, category=category, experience=experience)


def required_skills(connection, project, counts):
    skills = []
    for n, count in enumerate(counts, start=1):
        skill = execute(connection, """
            INSERT INTO public.skills (code, label) VALUES (:code, :label) RETURNING id
        """, code=f"skill-{n}", label=f"Skill {n}").scalar_one()
        execute(connection, """
            INSERT INTO public.project_skills (project_id, skill_id, required_level, required_count)
            VALUES (:project, :skill, 3, :count)
        """, project=project, skill=skill, count=count)
        skills.append(skill)
    return skills


def proficiency(connection, user, skill, level):
    execute(connection, """
        INSERT INTO public.user_skills (user_id, skill_id, proficiency) VALUES (:user, :skill, :level)
        ON CONFLICT (user_id, skill_id) DO UPDATE SET proficiency = excluded.proficiency
    """, user=user, skill=skill, level=level)


def linked_project(connection, people, limit=4):
    coordinator = account(connection, "coordinator", "coordinator")
    opportunity = add_opportunity(connection, coordinator, limit=limit)
    execute(connection, "UPDATE public.opportunities SET category = 'Computing' WHERE id = :id", id=opportunity)
    return add_project(connection, people.leader, opportunity=opportunity, state="active"), coordinator


def test_weighted_example_candidate_needs_consent_and_both_functions_agree(recommendation_db):
    db = recommendation_db
    candidate, other = db.people.candidate, db.people.other
    with db.owner.begin() as connection:
        project, _ = linked_project(connection, db.people)
        skills = required_skills(connection, project, (2, 1, 1))
        for skill in reversed(skills):
            for user in (candidate, other):
                proficiency(connection, user, skill, 3)
    preferences(db, other, 8, "Computing", 3)
    assert change(db, candidate, GRANT)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        result = score(connection, project, candidate)
        assert result[:7] == (*map(Decimal, ("41.25", "16.00", "15.00", "6.00", "78.25")), 4, 3)
        assert result.matched_skills == [
            {"skill_id": str(skill), "skill_label": f"Skill {n}", "gap": gap}
            for n, (skill, gap) in enumerate(zip(skills, (2, 1, 1)), start=1)
        ]
        recommendations = rank(connection, project)
        assert len(recommendations) == 1
        assert recommendations[0][:2] == (candidate, Decimal("78.25"))
        assert recommendations[0].explanation == {
            "coverage_score": 41.25, "availability_score": 16, "interest_score": 15, "experience_score": 6,
            "total_gap": 4, "covered_slots": 3, "matched_skills": result.matched_skills,
        }
        assert score(connection, project, other) is None
        assert change(db, candidate, WITHDRAW)
        assert rank(connection, project) == [] and score(connection, project, candidate) is None
    assert change(db, candidate, GRANT)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        assert score(connection, project, candidate).total_score == Decimal("78.25")
    print("RH019_SCORE gap=4 covered=3 components=41.25,16.00,15.00,6.00 total=78.25 unconsented=excluded")


def test_proficiency_threshold_repeated_slots_history_and_full_coverage(recommendation_db):
    db = recommendation_db
    p, candidate = db.people.project, db.people.candidate
    preferences(db, candidate)
    assert change(db, candidate, GRANT)
    with db.owner.begin() as connection:
        first, second = required_skills(connection, p, (2, 1))
        add_member(connection, p, db.people.other, ended=LATER)
        proficiency(connection, db.people.other, first, 5)
        proficiency(connection, candidate, first, 3)
        proficiency(connection, candidate, second, 2)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        result = score(connection, p, candidate)
        assert (result.coverage_score, result.total_gap, result.covered_slots) == (Decimal("18.33"), 3, 1)
        assert [skill["gap"] for skill in result.matched_skills] == [2]
    with db.owner.begin() as connection:
        proficiency(connection, db.people.leader, second, 3)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        result = score(connection, p, candidate)
        assert (result.coverage_score, result.total_gap, result.covered_slots) == (Decimal("27.50"), 2, 1)
    with db.owner.begin() as connection:
        add_member(connection, p, db.people.outsider)
        proficiency(connection, db.people.leader, first, 3)
        proficiency(connection, db.people.outsider, first, 3)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        result = score(connection, p, candidate)
        assert (result.coverage_score, result.total_gap, result.covered_slots, result.matched_skills) == (0, 0, 0, [])
    print("RH019_SCORE threshold=3 lower=ignored historical=ignored gap_before=3 gap_after=2 full_gap=0")


@pytest.mark.parametrize(("hours", "category", "experience", "expected"), [
    (None, None, None, ("0.00", "0.00", "0.00", "0.00")),
    (0, "computing", 2, ("0.00", "0.00", "4.00", "4.00")),
    (10, "Computing", 5, ("20.00", "15.00", "10.00", "45.00")),
    (12, "Computing ", 7, ("20.00", "0.00", "10.00", "30.00")),
])
def test_signals_caps_and_projects_without_required_skills(recommendation_db, hours, category, experience, expected):
    db = recommendation_db
    with db.owner.begin() as connection:
        p, _ = linked_project(connection, db.people)
    preferences(db, db.people.candidate, hours, category, experience)
    assert change(db, db.people.candidate, GRANT)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        result = score(connection, p, db.people.candidate)
        assert result[0] == 0 and result[5:] == (0, 0, [])
        assert result[1:5] == tuple(map(Decimal, expected))


def test_round_total_from_exact_fraction_and_independent_interest(recommendation_db):
    db = recommendation_db
    p, candidate = db.people.project, db.people.candidate
    with db.owner.begin() as connection:
        skill, = required_skills(connection, p, (6,))
        proficiency(connection, candidate, skill, 4)
        linked, _ = linked_project(connection, db.people)
        execute(connection, "INSERT INTO public.project_skills VALUES (:project, :skill, 3, 1)", project=linked, skill=skill)
    preferences(db, candidate, Decimal("0.001"), "Computing", 0)
    assert change(db, candidate, GRANT)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        result = score(connection, p, candidate)
        # 55/6 + 0.002 is just above 9.168 while its displayed parts give 9.17 + 0.00.
        assert result[:7] == (Decimal("9.17"), 0, 0, 0, Decimal("9.17"), 6, 1)
    preferences(db, candidate, Decimal("0.003"), "Computing", 0)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        # 55/6 + 0.006 = 9.17266... vs 9.17 + 0.01 when rounded separately.
        result = score(connection, p, candidate)
        assert result[:5] == (Decimal("9.17"), Decimal("0.01"), 0, 0, Decimal("9.17"))
    preferences(db, candidate, Decimal("0.0025"))
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        result = score(connection, p, candidate)
        assert result.availability_score == Decimal("0.01")
        assert all(value.as_tuple().exponent == -2 for value in result[:5])
    preferences(db, candidate, 10, "Computing", 5)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        assert score(connection, linked, candidate).total_score == Decimal("100.00")
        assert score(connection, p, candidate).interest_score == 0
    print("RH019_SCORE unrounded_total=9.17 displayed_parts=9.18 maximum=100.00 independent_interest=0.00")


def test_rank_limits_stable_ties_and_nulls(recommendation_db):
    db = recommendation_db
    p = db.people.project
    with db.owner.begin() as connection:
        users = [account(connection, f"rank-{n}") for n in range(51)]
    with db.app.begin() as connection:
        for user in reversed(users):
            actor(connection, user)
            assert connection.exec_driver_sql(GRANT).scalar_one()
    preferences(db, users[-1], 8)
    # The last low scorer has extra raw points, but ties at the returned score.
    preferences(db, users[-2], Decimal("0.002"))
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        assert [(r.user_id, r.total_score) for r in rank(connection, p, 1)] == [(users[-1], Decimal("16.00"))]
        result = rank(connection, p)
        assert [r.user_id for r in result] == [users[-1], *users[:49]]
        for limit in ("NULL", "0", "51", "-1"):
            rejects(connection, f"SELECT * FROM public.fn_recommend_team_members({p}, {limit})", "22023")
        for project, candidate in ((None, users[0]), (-1, users[0]), (p, None), (p, -1)):
            assert score(connection, project, candidate) is None
        assert rank(connection, None) == rank(connection, -1) == []
    print("RH019_RANK eligible=51 limits=1,50 invalid=22023 ties=user_id_asc inaccessible=empty")


def test_leader_scope_membership_capacity_and_project_status(recommendation_db):
    db = recommendation_db
    candidate = db.people.candidate
    p = db.people.project
    with db.owner.begin() as connection:
        linked, coordinator = linked_project(connection, db.people, limit=1)
        planning = add_project(connection, db.people.leader)
        completed = add_project(connection, db.people.leader, state="active")
        archived = add_project(connection, db.people.leader, state="active")
        for project, status in ((completed, "completed"), (archived, "archived")):
            execute(connection, "UPDATE public.projects SET status = :status WHERE id = :p", status=status, p=project)
        independent_full = add_project(connection, db.people.leader, capacity=1, state="active")
        add_member(connection, p, db.people.other)
    assert change(db, candidate, GRANT)
    assert change(db, db.people.leader, GRANT)
    with db.app.begin() as connection:
        for user in (None, db.people.outsider, db.people.other, db.people.admin, db.people.advisor, coordinator):
            actor(connection, user)
            assert score(connection, p, candidate) is None and rank(connection, p) == []
        actor(connection, db.people.leader)
        assert score(connection, p, db.people.leader) is None
        assert score(connection, p, candidate) is not None
        for project in (linked, independent_full, planning, completed, archived):
            assert score(connection, project, candidate) is None and rank(connection, project) == []
    with db.owner.begin() as connection:
        add_member(connection, p, candidate)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        assert score(connection, p, candidate) is None and rank(connection, p) == []
    print("RH019_AUTHZ actor=active_student_leader full_linked=empty full_independent=empty inactive_projects=empty member=excluded")


def test_candidate_role_active_memberships_and_historical_slots(recommendation_db):
    db = recommendation_db
    p, candidate = db.people.project, db.people.candidate
    assert change(db, candidate, GRANT)
    assert change(db, db.people.other, GRANT)
    assert change(db, db.people.outsider, GRANT)
    with db.owner.begin() as connection:
        execute(connection, "UPDATE public.users SET is_active = false WHERE id = :id", id=db.people.other)
        execute(connection, "DELETE FROM public.user_roles WHERE user_id = :id", id=db.people.outsider)
        for _ in range(2):
            add_project(connection, candidate, state="active")
        history = add_project(connection, db.people.advisor, state="active")
        add_member(connection, history, candidate, ended=LATER)
        add_member(connection, p, candidate, ended=LATER)
        for status in ("planning", "completed", "archived"):
            project = add_project(connection, db.people.advisor, state="planning" if status == "planning" else "active")
            add_member(connection, project, candidate)
            if status != "planning":
                execute(connection, "UPDATE public.projects SET status = :status WHERE id = :p", status=status, p=project)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        assert [row.user_id for row in rank(connection, p)] == [candidate]
        assert score(connection, p, candidate) is not None
        assert score(connection, p, db.people.other) is None
        assert score(connection, p, db.people.outsider) is None
    with db.owner.begin() as connection:
        add_member(connection, add_project(connection, db.people.advisor, state="active"), candidate)
    with db.app.begin() as connection:
        actor(connection, db.people.leader)
        assert score(connection, p, candidate) is None and rank(connection, p) == []
    print("RH019_AUTHZ two_active_plus_history_and_inactive_projects=eligible three_active=excluded inactive=excluded nonstudent=excluded")


def test_scoring_runtime_acl_and_reapply_preserve_consent_history(recommendation_db):
    db = recommendation_db
    p, candidate = db.people.project, db.people.candidate
    assert change(db, candidate, GRANT)
    with db.reader.begin() as connection:
        check_identity(connection, "rh_credential_reader")
        rejects(connection, f"SELECT * FROM public.fn_calculate_team_compatibility({p}, {candidate})")
        rejects(connection, f"SELECT * FROM public.fn_recommend_team_members({p}, 1)")
        rejects(connection, f"SELECT * FROM rh_team.rank_recommendation_candidates({p}, 1)")
    with db.owner.begin() as connection:
        connection.exec_driver_sql("SET LOCAL ROLE rh_observer")
        rejects(connection, f"SELECT * FROM public.fn_recommend_team_members({p}, 1)")
    with db.owner.connect() as connection:
        migrate(connection, CONSENT, downgrade=True)
        assert connection.exec_driver_sql("SELECT to_regprocedure('public.fn_recommend_team_members(bigint,integer)')").scalar_one() is None
        assert [event.event_kind for event in events(connection, candidate)] == ["granted"]
        connection.rollback()
        migrate(connection, HEAD)
    with db.app.begin() as connection:
        check_identity(connection, "rh_app")
        actor(connection, db.people.leader)
        assert [row.user_id for row in rank(connection, p)] == [candidate]
    with db.owner.begin() as connection:
        connection.exec_driver_sql("GRANT EXECUTE ON FUNCTION public.fn_recommend_team_members(bigint,integer) TO PUBLIC")
    with db.app.begin() as connection, pytest.raises(RuntimeIdentityError, match="recommendation"):
        check_identity(connection, "rh_app")
    print("RH019_MIGRATION scoring=0024-0023-0024 history=preserved reader=42501 observer=42501 public_drift=rejected")
