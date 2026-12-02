"""Read authorized tasks in measured order and call the native transition procedure."""

from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import datetime
from hashlib import sha256
import hmac
import json
import re
from typing import Annotated, Literal

from fastapi import Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.auth.errors import invalid_request
from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Input, InputTime, Page, Projection, Reference, ResourcePath
from .query import COMMAND_ERRORS, command, one, product_router, rows, visible_project


router = product_router("tasks")
TaskStatus = Literal["todo", "in_progress", "review", "done", "cancelled", "archived"]
Priority = Literal["low", "normal", "high"]


class Task(Projection):
    id: ID
    project_id: ID
    milestone_id: ID | None
    assignee_id: ID | None
    title: str
    priority: Priority
    status: TaskStatus
    due_at: AwareDatetime | None
    completed_at: AwareDatetime | None
    updated_at: AwareDatetime


class TaskQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=25, ge=1, le=100)
    status: TaskStatus | None = None
    priority: Priority | None = None
    assignee_id: Reference | None = None
    milestone_id: Reference | None = None
    due_from: InputTime | None = None
    due_to: InputTime | None = None
    cursor: str | None = Field(default=None, max_length=512)


class UpdateStatus(Input):
    expected_status: TaskStatus
    new_status: TaskStatus


class AppliedStatus(Projection):
    applied_status: TaskStatus


TASK_COLUMNS = "id, project_id, milestone_id, assignee_id, title, priority, status, due_at, completed_at, updated_at"
CURSOR_CONTEXT = b"researchhub/rh013/task-cursor/v1\x00"


def encode_part(data: bytes) -> str:
    return urlsafe_b64encode(data).decode("ascii").rstrip("=")


def cursor_context(project: int, query: TaskQuery) -> str:
    encoded = query.model_dump_json(exclude={"limit", "cursor"})
    return sha256(f"{project}:{encoded}".encode()).hexdigest()


def encode_cursor(key: bytes, context: str, task: Task) -> str:
    payload = encode_part(json.dumps([context, task.updated_at.isoformat(), task.id], separators=(",", ":")).encode())
    signature = encode_part(hmac.digest(key, CURSOR_CONTEXT + payload.encode("ascii"), "sha256"))
    return f"{payload}.{signature}"


def decode_cursor(key: bytes, context: str, cursor: str) -> tuple[datetime, int]:
    if re.fullmatch(r"[A-Za-z0-9_-]{1,430}\.[A-Za-z0-9_-]{43}", cursor) is None:
        raise invalid_request()
    payload, signature = cursor.split(".")
    expected = encode_part(hmac.digest(key, CURSOR_CONTEXT + payload.encode("ascii"), "sha256"))
    if not hmac.compare_digest(signature, expected):
        raise invalid_request()
    try:
        bound, at, task = json.loads(urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if bound != context:
            raise invalid_request()
        return datetime.fromisoformat(at), task
    except (ValueError, TypeError, UnicodeError):
        raise invalid_request() from None


@router.get("/projects/{project_id}/tasks", operation_id="list_project_tasks")
def list_tasks(
    request: Request, work: AuthenticatedWork, project_id: ResourcePath, query: Annotated[TaskQuery, Query()],
) -> Page[Task]:
    if query.due_from is not None and query.due_to is not None and query.due_from >= query.due_to:
        raise invalid_request()
    project = int(project_id)
    visible_project(work, project)
    context = cursor_context(project, query)
    key = request.app.state.tokens.key
    after_at, after_id = decode_cursor(key, context, query.cursor) if query.cursor is not None else (None, None)
    matching = rows(work, Task, f"""
        SELECT {TASK_COLUMNS} FROM public.tasks
        WHERE project_id=:project
          AND (CAST(:status AS text) IS NULL OR status=:status)
          AND (CAST(:priority AS text) IS NULL OR priority=:priority)
          AND (CAST(:assignee AS bigint) IS NULL OR assignee_id=:assignee)
          AND (CAST(:milestone AS bigint) IS NULL OR milestone_id=:milestone)
          AND (CAST(:due_from AS timestamptz) IS NULL OR due_at>=:due_from)
          AND (CAST(:due_to AS timestamptz) IS NULL OR due_at<:due_to)
          AND (CAST(:after_at AS timestamptz) IS NULL OR (updated_at,id) < (:after_at,CAST(:after_id AS bigint)))
        ORDER BY updated_at DESC, id DESC LIMIT :limit
    """, project=project, status=query.status, priority=query.priority,
        assignee=int(query.assignee_id) if query.assignee_id else None,
        milestone=int(query.milestone_id) if query.milestone_id else None,
        due_from=query.due_from, due_to=query.due_to, after_at=after_at, after_id=after_id, limit=query.limit + 1)
    items = matching[:query.limit]
    more = len(matching) > query.limit
    return Page[Task](items=items, has_more=more, next_cursor=encode_cursor(key, context, items[-1]) if more else None)


@router.get("/tasks/{task_id}", operation_id="get_task")
def get_task(work: AuthenticatedWork, task_id: ResourcePath) -> Task:
    return one(work, Task, f"SELECT {TASK_COLUMNS} FROM public.tasks WHERE id=:id", id=int(task_id))


@router.patch("/tasks/{task_id}/status", operation_id="update_task_status", responses=COMMAND_ERRORS)
def update_status(work: AuthenticatedWork, task_id: ResourcePath, payload: UpdateStatus) -> AppliedStatus:
    return command(work, AppliedStatus, """
        CALL public.sp_update_task_status(CAST(:id AS bigint), :expected, :new, NULL)
    """, id=int(task_id), expected=payload.expected_status, new=payload.new_status)
