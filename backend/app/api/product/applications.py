"""Application reads and submission through its native PostgreSQL procedure."""

from typing import Annotated, Literal

from fastapi import Body, Query, Response
from pydantic import AwareDatetime

from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Input, Page, PageQuery, Projection, Reference, ResourcePath
from .query import COMMAND_ERRORS, command, offset_page, one, product_router


router = product_router("applications")
ApplicationStatus = Literal["submitted", "under_review", "accepted", "rejected", "withdrawn"]


class Application(Projection):
    id: ID
    project_id: ID
    opportunity_id: ID
    submitted_at: AwareDatetime
    status: ApplicationStatus


class ApplicationFilter(PageQuery):
    status: ApplicationStatus | None = None
    project_id: Reference | None = None


class ApplicationSubmitted(Projection):
    application_id: ID


APPLICATIONS = "SELECT id, project_id, opportunity_id, submitted_at, status FROM public.applications"


@router.get("/applications", operation_id="list_applications")
def list_applications(work: AuthenticatedWork, query: Annotated[ApplicationFilter, Query()]) -> Page[Application]:
    return offset_page(work, Application, APPLICATIONS + """
        WHERE (CAST(:status AS text) IS NULL OR status=:status)
          AND (CAST(:project AS bigint) IS NULL OR project_id=:project)
        ORDER BY submitted_at DESC, id DESC
    """, query, status=query.status, project=int(query.project_id) if query.project_id else None)


@router.get("/applications/{application_id}", operation_id="get_application")
def get_application(work: AuthenticatedWork, application_id: ResourcePath) -> Application:
    return one(work, Application, APPLICATIONS + " WHERE id=:id", id=int(application_id))


@router.post("/projects/{project_id}/applications", operation_id="submit_application",
             status_code=201, responses=COMMAND_ERRORS)
def submit_application(
    work: AuthenticatedWork, project_id: ResourcePath, response: Response, payload: Input = Body(default=Input()),
) -> ApplicationSubmitted:
    result = command(
        work, ApplicationSubmitted, "CALL public.sp_submit_application(CAST(:id AS bigint), NULL)", id=int(project_id),
    )
    response.headers["Location"] = f"/api/v1/applications/{result.application_id}"
    return result
