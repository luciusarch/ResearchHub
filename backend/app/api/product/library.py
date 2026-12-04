"""Expose the versioned library and the two native resource commands."""

from typing import Annotated

from pydantic import StringConstraints

from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Input, Page, Projection, Reference, ResourcePath, Search
from .query import COMMAND_ERRORS, command, offset_page, one, product_router
from .reports import RESOURCE_SEARCH, ResearchResource


router = product_router("library")

Title = Annotated[str, StringConstraints(min_length=1, max_length=300, pattern=r"^[^\x00]+$")]
Doi = Annotated[str, StringConstraints(max_length=512, pattern=r"^[^\x00]*$")]
Url = Annotated[str, StringConstraints(max_length=2048, pattern=r"^[^\x00]*$")]
Notes = Annotated[str, StringConstraints(max_length=4000, pattern=r"^[^\x00]*$")]


class ResourceCreate(Input):
    title: Title
    doi: Doi | None = None
    url: Url | None = None
    notes: Notes | None = None


class ResourceEdit(Input):
    expected_version: Reference
    title: Title
    url: Url | None = None
    notes: Notes | None = None


class ResourceEdited(Projection):
    edit_version: ID


class ResourceCreated(ResourceEdited):
    resource_id: ID


class VersionedResource(ResearchResource):
    edit_version: ID


class LibraryPage(Page[VersionedResource]):
    can_write: bool


class LibraryCapability(Projection):
    can_write: bool


@router.get("/projects/{project_id}/library-resources", operation_id="list_library_resources")
def library_resources(work: AuthenticatedWork, project_id: ResourcePath, query: Search) -> LibraryPage:
    project = int(project_id)
    scope = one(work, LibraryCapability, """
        SELECT p.status = 'active' AND EXISTS (
            SELECT FROM public.project_members AS m
            WHERE m.project_id = p.id AND m.user_id = :actor
              AND m.member_role = 'leader' AND m.ended_at IS NULL
        ) AS can_write
        FROM public.projects AS p WHERE p.id = :id
    """, id=project, actor=work.identity.id)
    page = offset_page(work, VersionedResource, """
        SELECT id,title,doi,url,notes,edit_version FROM public.research_resources
    """ + RESOURCE_SEARCH, query, id=project, q=query.q)
    return LibraryPage(items=page.items, has_more=page.has_more, next_offset=page.next_offset,
                       can_write=scope.can_write)


@router.post("/projects/{project_id}/resources", operation_id="create_research_resource",
             status_code=201, responses=COMMAND_ERRORS)
def create_resource(work: AuthenticatedWork, project_id: ResourcePath, payload: ResourceCreate) -> ResourceCreated:
    return command(work, ResourceCreated, """
        CALL public.sp_create_research_resource(CAST(:project AS bigint), :title, :doi, :url, :notes, NULL, NULL)
    """, project=int(project_id), title=payload.title, doi=payload.doi, url=payload.url, notes=payload.notes)


@router.patch("/projects/{project_id}/resources/{resource_id}", operation_id="edit_research_resource",
              responses=COMMAND_ERRORS)
def edit_resource(work: AuthenticatedWork, project_id: ResourcePath, resource_id: ResourcePath,
                  payload: ResourceEdit) -> ResourceEdited:
    return command(work, ResourceEdited, """
        CALL public.sp_edit_research_resource(
            CAST(:project AS bigint), CAST(:resource AS bigint), CAST(:version AS bigint), :title, :url, :notes, NULL
        )
    """, project=int(project_id), resource=int(resource_id), version=int(payload.expected_version),
        title=payload.title, url=payload.url, notes=payload.notes)
