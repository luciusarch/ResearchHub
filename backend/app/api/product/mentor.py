"""Expose mentor commands and scoped projections under the existing actor transaction."""

from typing import Annotated

from fastapi import Query
from pydantic import AwareDatetime, StringConstraints
from sqlalchemy.exc import DBAPIError

from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Input, InputTime, Page, Paging, Projection, Reference, ResourcePath
from .projects import ProjectStatus
from .query import COMMAND_ERRORS, command, hidden, offset_page, product_router
from .reports import MENTOR_WINDOW, MentorFilter, MentorSession


router = product_router("mentor")


class AssignedMentorProject(Projection):
    project_id: ID
    title: str
    status: ProjectStatus


class ManagedMentorSession(MentorSession):
    session_version: ID


class CompletedMentorFeedback(Projection):
    session_id: ID
    scheduled_at: AwareDatetime
    feedback: str | None


class MentorSchedule(Input):
    scheduled_at: InputTime


class ExpectedSessionVersion(Input):
    expected_version: Reference


class MentorReschedule(MentorSchedule, ExpectedSessionVersion):
    pass


class MentorComplete(ExpectedSessionVersion):
    feedback: Annotated[str, StringConstraints(max_length=4000, pattern=r"^[^\x00]*$")] | None = None


class MentorChanged(Projection):
    session_version: ID


class MentorScheduled(MentorChanged):
    session_id: ID


@router.get("/mentor/assigned-projects", operation_id="list_mentor_assigned_projects")
def assigned_projects(work: AuthenticatedWork, query: Paging) -> Page[AssignedMentorProject]:
    return offset_page(work, AssignedMentorProject, """
        SELECT p.id AS project_id, p.title, p.status
        FROM public.project_advisors AS a JOIN public.projects AS p ON p.id=a.project_id
        WHERE a.advisor_id=:actor AND a.ended_at IS NULL AND EXISTS (
            SELECT FROM public.user_roles AS ur JOIN public.roles AS r ON r.id=ur.role_id
            WHERE ur.user_id=:actor AND r.code='advisor'
        )
        ORDER BY p.id
    """, query, actor=work.identity.id)


@router.get("/mentor/managed-sessions", operation_id="list_managed_mentor_sessions")
def managed_sessions(work: AuthenticatedWork, query: Annotated[MentorFilter, Query()]) -> Page[ManagedMentorSession]:
    return offset_page(work, ManagedMentorSession, """
        SELECT id,project_id,advisor_id,scheduled_at,status,feedback,session_version FROM public.mentor_sessions
    """ + MENTOR_WINDOW, query, upcoming=query.window == "upcoming")


@router.post("/projects/{project_id}/mentor-sessions", operation_id="schedule_mentor_session",
             status_code=201, responses=COMMAND_ERRORS)
def schedule_session(work: AuthenticatedWork, project_id: ResourcePath, payload: MentorSchedule) -> MentorScheduled:
    return command(work, MentorScheduled, """
        CALL public.sp_schedule_mentor_session(CAST(:project AS bigint), :scheduled_at, NULL, NULL)
    """, project=int(project_id), scheduled_at=payload.scheduled_at)


@router.patch("/projects/{project_id}/mentor-sessions/{session_id}/reschedule",
              operation_id="reschedule_mentor_session", responses=COMMAND_ERRORS)
def reschedule_session(work: AuthenticatedWork, project_id: ResourcePath, session_id: ResourcePath,
                       payload: MentorReschedule) -> MentorChanged:
    return command(work, MentorChanged, """
        CALL public.sp_reschedule_mentor_session(
            CAST(:project AS bigint), CAST(:session AS bigint), CAST(:version AS bigint), :scheduled_at, NULL
        )
    """, project=int(project_id), session=int(session_id), version=int(payload.expected_version),
        scheduled_at=payload.scheduled_at)


@router.post("/projects/{project_id}/mentor-sessions/{session_id}/complete",
             operation_id="complete_mentor_session", responses=COMMAND_ERRORS)
def complete_session(work: AuthenticatedWork, project_id: ResourcePath, session_id: ResourcePath,
                     payload: MentorComplete) -> MentorChanged:
    return command(work, MentorChanged, """
        CALL public.sp_complete_mentor_session(
            CAST(:project AS bigint), CAST(:session AS bigint), CAST(:version AS bigint), :feedback, NULL
        )
    """, project=int(project_id), session=int(session_id), version=int(payload.expected_version),
        feedback=payload.feedback)


@router.post("/projects/{project_id}/mentor-sessions/{session_id}/cancel",
             operation_id="cancel_mentor_session", responses=COMMAND_ERRORS)
def cancel_session(work: AuthenticatedWork, project_id: ResourcePath, session_id: ResourcePath,
                   payload: ExpectedSessionVersion) -> MentorChanged:
    return command(work, MentorChanged, """
        CALL public.sp_cancel_mentor_session(
            CAST(:project AS bigint), CAST(:session AS bigint), CAST(:version AS bigint), NULL
        )
    """, project=int(project_id), session=int(session_id), version=int(payload.expected_version))


@router.get("/projects/{project_id}/mentor-feedback", operation_id="list_completed_mentor_feedback")
def mentor_feedback(work: AuthenticatedWork, project_id: ResourcePath, query: Paging) -> Page[CompletedMentorFeedback]:
    try:
        return offset_page(work, CompletedMentorFeedback, """
            SELECT session_id,scheduled_at,feedback
            FROM public.fn_completed_mentor_feedback(CAST(:project AS bigint))
            ORDER BY scheduled_at,session_id
        """, query, project=int(project_id))
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == "42501":
            raise hidden() from None
        raise
