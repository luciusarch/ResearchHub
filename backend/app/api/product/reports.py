"""Read authorized native reports without reconstructing their aggregate scope."""

from typing import Annotated, Literal

from fastapi import Query, Response
from pydantic import AwareDatetime
from sqlalchemy import text

from app.auth.errors import AuthError, invalid_request
from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, InputTime, Money, Page, PageQuery, Paging, Projection, Reference, ResourcePath, Search
from .projects import ProjectStatus
from .query import offset_page, one, product_router, rows, visible_project
from .tasks import TASK_COLUMNS, Task


router = product_router("reports")


class Progress(Projection):
    project_id: ID
    eligible_count: int
    done_count: int
    progress_pct: Money


class Workload(Projection):
    project_id: ID
    user_id: ID
    open_count: int
    done_count: int


class Success(Projection):
    project_id: ID
    application_count: int
    accepted_count: int
    published_avg_score: Money | None


class DeskFinance(Projection):
    currency: str
    allocated_amount: Money
    approved_amount: Money
    pending_amount: Money
    remaining_amount: Money


class Dashboard(Projection):
    visible_projects_by_status: dict[ProjectStatus, int]
    visible_active_project_count: int
    visible_open_task_count: int
    open_opportunity_count: int
    upcoming_tasks: list[Task]
    project_progress: list[Progress]
    budgets_by_currency: list[DeskFinance]


class ResearchResource(Projection):
    id: ID
    title: str
    doi: str | None
    url: str | None
    notes: str | None


class MentorWorkload(Projection):
    advisor_id: ID
    active_project_count: int
    upcoming_session_count: int


class MentorSession(Projection):
    id: ID
    project_id: ID
    advisor_id: ID
    scheduled_at: AwareDatetime
    status: Literal["scheduled", "completed", "cancelled"]
    feedback: str | None


class MentorFilter(PageQuery):
    window: Literal["all", "upcoming"] = "all"


class Skill(Projection):
    id: ID
    code: str
    label: str


class StudentSkill(Projection):
    skill_id: ID
    skill_label: str
    proficiency: int


class MaskedProfile(Projection):
    user_id: ID
    display_name: str
    masked_email: str | None
    masked_phone: str | None


AuditAction = Literal["project_created", "application_submitted", "member_added", "task_status_changed", "expense_approved",
                      "user_role_assigned", "user_role_revoked", "user_account_status_changed", "password_changed"]
AuditEntity = Literal["project", "application", "task", "expense", "user"]


class AuditEvent(Projection):
    id: ID
    actor_id: ID
    action: AuditAction
    entity_type: AuditEntity
    entity_id: ID
    occurred_at: AwareDatetime


class AuditFilter(PageQuery):
    action: AuditAction | None = None
    entity_type: AuditEntity | None = None
    actor_id: Reference | None = None
    occurred_from: InputTime | None = None
    occurred_to: InputTime | None = None


PROGRESS = "SELECT project_id,eligible_count,done_count,progress_pct FROM public.v_project_progress"
RESOURCE_SEARCH = """
    WHERE project_id=:id AND (CAST(:q AS text) IS NULL OR position(lower(:q) in lower(title))>0
         OR position(lower(:q) in lower(coalesce(doi,'')))>0)
    ORDER BY id
"""
MENTOR_WINDOW = """
    WHERE NOT :upcoming OR (status='scheduled' AND scheduled_at>statement_timestamp())
    ORDER BY scheduled_at,id
"""


@router.get("/projects/{project_id}/progress", operation_id="get_project_progress")
def project_progress(work: AuthenticatedWork, project_id: ResourcePath) -> Progress:
    return one(work, Progress, PROGRESS + " WHERE project_id=:id", id=int(project_id))


@router.get("/projects/{project_id}/workload", operation_id="list_project_workload")
def project_workload(work: AuthenticatedWork, project_id: ResourcePath, query: Paging) -> Page[Workload]:
    project = int(project_id)
    visible_project(work, project)
    return offset_page(work, Workload, """
        SELECT project_id,user_id,open_count,done_count FROM public.v_team_workload
        WHERE project_id=:id ORDER BY user_id
    """, query, id=project)


@router.get("/projects/{project_id}/success", operation_id="get_project_success")
def project_success(work: AuthenticatedWork, project_id: ResourcePath) -> Success:
    return one(work, Success, """
        SELECT project_id,application_count,accepted_count,published_avg_score
        FROM public.v_project_success_stats WHERE project_id=:id
    """, id=int(project_id))


@router.get("/dashboard/summary", operation_id="get_dashboard_summary")
def dashboard(work: AuthenticatedWork) -> Dashboard:
    projects = dict(work.execute(text("SELECT status,count(*) FROM public.projects GROUP BY status")).all())
    counts = work.execute(text("""
        SELECT (SELECT count(*) FROM public.tasks WHERE status IN ('todo','in_progress','review')) AS tasks,
               (SELECT count(*) FROM public.v_active_opportunities) AS opportunities
    """)).one()
    scheduled = rows(work, Task, f"""
        SELECT {TASK_COLUMNS} FROM public.tasks
        WHERE due_at>=statement_timestamp() AND status IN ('todo','in_progress','review')
        ORDER BY due_at,id LIMIT 5
    """)
    progress = rows(work, Progress, PROGRESS + " ORDER BY project_id DESC LIMIT 5")
    currencies = rows(work, DeskFinance, """
        SELECT currency,sum(allocated_amount) AS allocated_amount,sum(approved_amount) AS approved_amount,
               sum(pending_amount) AS pending_amount,sum(remaining_amount) AS remaining_amount
        FROM public.v_project_budget_summary GROUP BY currency ORDER BY currency
    """)
    return Dashboard(
        visible_projects_by_status=projects, visible_active_project_count=projects.get("active", 0),
        visible_open_task_count=counts.tasks, open_opportunity_count=counts.opportunities,
        upcoming_tasks=scheduled, project_progress=progress, budgets_by_currency=currencies,
    )


@router.get("/projects/{project_id}/resources", operation_id="list_project_resources")
def resources(work: AuthenticatedWork, project_id: ResourcePath, query: Search) -> Page[ResearchResource]:
    project = int(project_id)
    visible_project(work, project)
    return offset_page(work, ResearchResource, """
        SELECT id,title,doi,url,notes FROM public.research_resources
    """ + RESOURCE_SEARCH, query, id=project, q=query.q)


@router.get("/mentor/workload", operation_id="list_mentor_workload")
def mentor_workload(work: AuthenticatedWork, query: Paging) -> Page[MentorWorkload]:
    return offset_page(work, MentorWorkload, """
        SELECT advisor_id,active_project_count,upcoming_session_count
        FROM public.v_mentor_workload ORDER BY advisor_id
    """, query)


@router.get("/mentor/sessions", operation_id="list_mentor_sessions")
def mentor_sessions(work: AuthenticatedWork, query: Annotated[MentorFilter, Query()]) -> Page[MentorSession]:
    return offset_page(work, MentorSession, """
        SELECT id,project_id,advisor_id,scheduled_at,status,feedback FROM public.mentor_sessions
    """ + MENTOR_WINDOW, query, upcoming=query.window == "upcoming")


@router.get("/skills", operation_id="list_skills")
def skills(work: AuthenticatedWork, query: Search) -> Page[Skill]:
    return offset_page(work, Skill, """
        SELECT id,code,label FROM public.skills
        WHERE (CAST(:q AS text) IS NULL OR position(lower(:q) in lower(label))>0)
        ORDER BY label,id
    """, query, q=query.q)


@router.get("/me/skills", operation_id="list_own_skills")
def own_skills(work: AuthenticatedWork, query: Paging) -> Page[StudentSkill]:
    return offset_page(work, StudentSkill, """
        SELECT skill_id,skill_label,proficiency FROM public.v_student_skills
        WHERE user_id=:actor AND skill_id IS NOT NULL ORDER BY skill_id
    """, query, actor=work.identity.id)


@router.get("/students/masked", operation_id="list_masked_students")
def masked_students(work: AuthenticatedWork, query: Search) -> Page[MaskedProfile]:
    return offset_page(work, MaskedProfile, """
        SELECT user_id,display_name,masked_email,masked_phone FROM public.v_masked_student_profiles
        WHERE (CAST(:q AS text) IS NULL OR position(lower(:q) in lower(display_name))>0)
        ORDER BY user_id
    """, query, q=query.q)


@router.get("/admin/audit-events", operation_id="list_admin_audit_events")
def audit_events(work: AuthenticatedWork, response: Response, query: Annotated[AuditFilter, Query()]) -> Page[AuditEvent]:
    if "admin" not in work.identity.roles:
        raise AuthError(403, "forbidden", "Operation not permitted.")
    response.headers["Cache-Control"] = "no-store"
    if query.occurred_from is not None and query.occurred_to is not None and query.occurred_from >= query.occurred_to:
        raise invalid_request()
    return offset_page(work, AuditEvent, """
        SELECT id,actor_id,action,entity_type,entity_id,occurred_at FROM public.v_audit_events
        WHERE action IN ('project_created','application_submitted','member_added','task_status_changed','expense_approved',
                         'user_role_assigned','user_role_revoked','user_account_status_changed','password_changed')
          AND (CAST(:action AS text) IS NULL OR action=:action)
          AND (CAST(:entity AS text) IS NULL OR entity_type=:entity)
          AND (CAST(:actor AS bigint) IS NULL OR actor_id=:actor)
          AND (CAST(:from_time AS timestamptz) IS NULL OR occurred_at>=:from_time)
          AND (CAST(:to_time AS timestamptz) IS NULL OR occurred_at<:to_time)
        ORDER BY occurred_at DESC,id DESC
    """, query, action=query.action, entity=query.entity_type,
        actor=int(query.actor_id) if query.actor_id else None,
        from_time=query.occurred_from, to_time=query.occurred_to)
