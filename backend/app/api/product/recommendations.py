"""Expose the actor's preferences and the authorized canonical recommendation projection."""

from decimal import Decimal
from typing import Annotated

from fastapi import Query, Response
from pydantic import AwareDatetime, Field, PlainSerializer, StringConstraints
from sqlalchemy import text

from app.auth.errors import AuthError
from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Input, Money, Projection, Reference, ResourcePath
from .query import COMMAND_ERRORS, hidden, model_row, one, product_router

router = product_router("team-builder")

HoursInput = Annotated[str, StringConstraints(
    max_length=64, pattern=r"^(0|[1-9][0-9]*)(\.[0-9]+)?$",
)]
Hours = Annotated[Decimal, PlainSerializer(lambda hours: format(hours, "f"), return_type=str)]
Count = Annotated[int, Field(ge=0), PlainSerializer(str, return_type=str)]
Score = Annotated[Money, Field(ge=0, le=100)]


class Preferences(Input):
    availability_hours: HoursInput | None
    interest_category: str | None = Field(max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$")
    experience_count: int | None = Field(ge=0, le=2147483647)


class Consent(Input):
    version: int = Field(ge=1, le=2147483647)


class Profile(Projection):
    current_consent_version: int
    consent_version: int | None
    consent_granted_at: AwareDatetime | None
    consent_withdrawn_at: AwareDatetime | None
    participating: bool
    availability_hours: Hours | None
    interest_category: str | None
    experience_count: int | None


class ConsentResult(Projection):
    changed: bool
    profile: Profile


class MatchedSkill(Projection):
    skill_id: Reference
    skill_label: str
    gap: int = Field(gt=0, le=2147483647)


class Explanation(Projection):
    coverage_score: Score
    availability_score: Score
    interest_score: Score
    experience_score: Score
    total_gap: Count
    covered_slots: Count
    matched_skills: list[MatchedSkill]


class Candidate(Projection):
    user_id: ID
    display_name: str
    total_score: Score
    explanation: Explanation


class RecommendationFilter(Projection):
    limit: int = Field(default=10, ge=1, le=50)


class Recommendations(Projection):
    items: list[Candidate]


def student_only(work):
    if "student" not in work.identity.roles:
        raise AuthError(403, "forbidden", "Operation not permitted.")


def profile(work):
    return one(work, Profile, """
        SELECT current_consent_version, consent_version, consent_granted_at, consent_withdrawn_at,
               participating, availability_hours, interest_category, experience_count
        FROM rh_team.get_recommendation_profile()
    """)


def no_store(response):
    response.headers["Cache-Control"] = "private, no-store"


@router.get("/team-builder/profile", operation_id="get_recommendation_profile")
def get_profile(work: AuthenticatedWork, response: Response) -> Profile:
    student_only(work)
    no_store(response)
    return profile(work)


@router.patch("/team-builder/preferences", operation_id="update_recommendation_preferences", responses=COMMAND_ERRORS)
def edit_preferences(work: AuthenticatedWork, payload: Preferences, response: Response) -> Profile:
    student_only(work)
    work.execute(text("""
        SELECT rh_team.update_recommendation_preferences(CAST(:hours AS numeric), :category, :experience)
    """), {"hours": payload.availability_hours, "category": payload.interest_category,
           "experience": payload.experience_count})
    no_store(response)
    return profile(work)


@router.post("/team-builder/consent", operation_id="grant_recommendation_consent", responses=COMMAND_ERRORS)
def grant_consent(work: AuthenticatedWork, payload: Consent, response: Response) -> ConsentResult:
    student_only(work)
    changed = work.execute(text("SELECT rh_team.grant_recommendation_consent(:version)"),
                           {"version": payload.version}).scalar_one()
    no_store(response)
    return ConsentResult(changed=changed, profile=profile(work))


@router.post("/team-builder/withdrawal", operation_id="withdraw_recommendation_consent", responses=COMMAND_ERRORS)
def withdraw_consent(work: AuthenticatedWork, response: Response, payload: Input) -> ConsentResult:
    student_only(work)
    changed = work.execute(text("SELECT rh_team.withdraw_recommendation_consent()")).scalar_one()
    no_store(response)
    return ConsentResult(changed=changed, profile=profile(work))


class RequiredSkill(Projection):
    skill_id: Reference
    skill_label: str
    required_proficiency: int
    required_members: int
    qualified_active_members: Count
    gap: int


class RecommendationContext(Projection):
    project_id: ID
    capacity: int
    active_members: int
    remaining_capacity: int
    total_gap: Count
    required_skills: list[RequiredSkill]


@router.get("/projects/{project_id}/recommendation-context", operation_id="get_recommendation_context")
def get_recommendation_context(
    work: AuthenticatedWork, project_id: ResourcePath, response: Response,
) -> RecommendationContext:
    result = one(work, RecommendationContext, """
        SELECT CAST(:project AS bigint) AS project_id, context.*
        FROM rh_team.recommendation_project_context(:project) AS context
    """, project=int(project_id))
    no_store(response)
    return result


@router.get("/projects/{project_id}/recommendations", operation_id="list_team_recommendations")
def list_recommendations(
    work: AuthenticatedWork, project_id: ResourcePath, query: Annotated[RecommendationFilter, Query()], response: Response,
) -> Recommendations:
    result = work.execute(text("""
        WITH authorized AS MATERIALIZED (
            SELECT CAST(:project AS bigint) AS id WHERE rh_team.can_discover_recommendations(:project)
        )
        SELECT ranked.user_id, ranked.total_score, ranked.explanation,
               rh_team.recommendation_candidate_name(a.id, ranked.user_id) AS display_name
        FROM authorized AS a
        LEFT JOIN LATERAL public.fn_recommend_team_members(a.id, :limit) AS ranked ON true
        ORDER BY ranked.total_score DESC, ranked.user_id ASC
    """), {"project": int(project_id), "limit": query.limit}).mappings().all()
    if not result:
        raise hidden()
    no_store(response)
    return Recommendations(items=[model_row(Candidate, row) for row in result if row["user_id"] is not None])


@router.get("/projects/{project_id}/recommendations/{candidate_id}", operation_id="get_team_compatibility")
def get_compatibility(
    work: AuthenticatedWork, project_id: ResourcePath, candidate_id: ResourcePath, response: Response,
) -> Candidate:
    result = one(work, Candidate, """
        SELECT CAST(:candidate AS bigint) AS user_id, s.total_score,
               rh_team.recommendation_candidate_name(:project, :candidate) AS display_name,
               pg_catalog.jsonb_build_object(
                   'coverage_score', s.coverage_score, 'availability_score', s.availability_score,
                   'interest_score', s.interest_score, 'experience_score', s.experience_score,
                   'total_gap', s.total_gap, 'covered_slots', s.covered_slots, 'matched_skills', s.matched_skills
               ) AS explanation
        FROM public.fn_calculate_team_compatibility(:project, :candidate) AS s
    """, project=int(project_id), candidate=int(candidate_id))
    no_store(response)
    return result
