"""Project reads and authorized child projections."""

from typing import Annotated, Literal

from fastapi import Query, Response
from pydantic import AwareDatetime, Field

from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Input, InputTime, Money, Page, Paging, Projection, Reference, ResourcePath, SearchPage
from .query import COMMAND_ERRORS, command, offset_page, one, product_router, visible_project


router = product_router("projects")
ProjectStatus = Literal["planning", "active", "completed", "archived"]


class Project(Projection):
    id: ID
    title: str
    summary: str
    status: ProjectStatus
    starts_at: AwareDatetime
    target_end_at: AwareDatetime | None
    opportunity_id: ID | None
    created_at: AwareDatetime


class ProjectDetail(Project):
    progress_pct: Money | None
    remaining_amount: Money | None
    published_avg_score: Money | None


class ProjectFilter(SearchPage):
    status: ProjectStatus | None = None


class Member(Projection):
    user_id: ID
    member_role: Literal["leader", "member"]
    joined_at: AwareDatetime
    display_name: str | None


class ProjectSkill(Projection):
    skill_id: ID
    label: str
    required_level: int
    required_count: int


class Milestone(Projection):
    id: ID
    title: str
    due_at: AwareDatetime
    status: Literal["open", "done", "cancelled"]


PROJECT_COLUMNS = """
    p.id, p.title, p.summary, p.status, p.starts_at, p.target_end_at, p.opportunity_id, p.created_at
"""


@router.get("/projects", operation_id="list_projects")
def list_projects(work: AuthenticatedWork, query: Annotated[ProjectFilter, Query()]) -> Page[Project]:
    return offset_page(work, Project, f"""
        SELECT {PROJECT_COLUMNS} FROM public.projects AS p
        WHERE (CAST(:status AS text) IS NULL OR p.status=:status)
          AND (CAST(:q AS text) IS NULL OR position(lower(:q) in lower(p.title))>0)
        ORDER BY p.created_at DESC, p.id DESC
    """, query, status=query.status, q=query.q)


@router.get("/projects/{project_id}", operation_id="get_project")
def get_project(work: AuthenticatedWork, project_id: ResourcePath) -> ProjectDetail:
    return one(work, ProjectDetail, f"""
        SELECT {PROJECT_COLUMNS},
               public.fn_calculate_project_progress(p.id) AS progress_pct,
               public.fn_get_remaining_budget(p.id) AS remaining_amount,
               public.fn_calculate_project_eval_score(p.id) AS published_avg_score
        FROM public.projects AS p WHERE p.id=:id
    """, id=int(project_id))


@router.get("/projects/{project_id}/members", operation_id="list_project_members")
def list_members(work: AuthenticatedWork, project_id: ResourcePath, query: Paging) -> Page[Member]:
    project = int(project_id)
    visible_project(work, project)
    return offset_page(work, Member, """
        SELECT m.user_id, m.member_role, m.joined_at, s.display_name
        FROM public.project_members AS m
        LEFT JOIN public.v_masked_student_profiles AS s ON s.user_id=m.user_id
        WHERE m.project_id=:id AND m.ended_at IS NULL
        ORDER BY m.joined_at, m.user_id
    """, query, id=project)


@router.get("/projects/{project_id}/skills", operation_id="list_project_skills")
def list_project_skills(work: AuthenticatedWork, project_id: ResourcePath, query: Paging) -> Page[ProjectSkill]:
    project = int(project_id)
    visible_project(work, project)
    return offset_page(work, ProjectSkill, """
        SELECT p.skill_id, s.label, p.required_level, p.required_count FROM public.project_skills AS p
        JOIN public.skills AS s ON s.id=p.skill_id
        WHERE p.project_id=:id ORDER BY p.skill_id
    """, query, id=project)


@router.get("/projects/{project_id}/milestones", operation_id="list_project_milestones")
def list_milestones(work: AuthenticatedWork, project_id: ResourcePath, query: Paging) -> Page[Milestone]:
    project = int(project_id)
    visible_project(work, project)
    return offset_page(work, Milestone, """
        SELECT id, title, due_at, status FROM public.milestones
        WHERE project_id=:id ORDER BY due_at, id
    """, query, id=project)


class CreateProject(Input):
    title: str = Field(min_length=1, max_length=256, pattern=r"^[^\x00]+$")
    summary: str = Field(min_length=1, max_length=4000, pattern=r"^[^\x00]+$")
    starts_at: InputTime
    target_end_at: InputTime | None = None
    opportunity_id: Reference | None = None
    independent_team_limit: int | None = Field(default=None, ge=1, le=2147483647)


class ProjectCreated(Projection):
    project_id: ID


class AddMember(Input):
    candidate_id: Reference


class MemberAdded(Projection):
    member_user_id: ID


@router.post("/projects", operation_id="create_project", status_code=201, responses=COMMAND_ERRORS)
def create_project(work: AuthenticatedWork, payload: CreateProject, response: Response) -> ProjectCreated:
    result = command(work, ProjectCreated, """
        CALL public.sp_create_project(:title, :summary, CAST(:starts AS timestamptz),
             CAST(:ends AS timestamptz), CAST(:opportunity AS bigint), CAST(:limit AS integer), NULL)
    """, title=payload.title, summary=payload.summary, starts=payload.starts_at,
        ends=payload.target_end_at, opportunity=int(payload.opportunity_id) if payload.opportunity_id else None,
        limit=payload.independent_team_limit)
    response.headers["Location"] = f"/api/v1/projects/{result.project_id}"
    return result


@router.post("/projects/{project_id}/members", operation_id="add_project_member", responses=COMMAND_ERRORS)
def add_member(work: AuthenticatedWork, project_id: ResourcePath, payload: AddMember) -> MemberAdded:
    return command(work, MemberAdded, """
        CALL public.sp_add_project_member(CAST(:project AS bigint), CAST(:candidate AS bigint), NULL)
    """, project=int(project_id), candidate=int(payload.candidate_id))
