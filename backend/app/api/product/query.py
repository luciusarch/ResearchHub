"""Execute reviewed, parameterized product queries on the authenticated work connection."""

from fastapi import APIRouter, Request
from fastapi.routing import APIRoute
from pydantic import ValidationError
from sqlalchemy import text

from app.auth.errors import AuthError
from .contracts import MAX_OFFSET, ErrorResponse, Page


class BoundedBodyRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()
        if not self.methods.intersection({"POST", "PATCH"}):
            return original

        async def bounded(request):
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 65536:
                    raise AuthError(413, "request_too_large", "Request body too large.")
                body.extend(chunk)
            pending = True

            async def receive():
                nonlocal pending
                if pending:
                    pending = False
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await request.receive()

            return await original(Request(request.scope, receive=receive))

        return bounded


def product_router(tag):
    return APIRouter(
        prefix="/api/v1", tags=[tag], route_class=BoundedBodyRoute,
        responses={
            401: {"model": ErrorResponse, "description": "Authentication required"},
            403: {"model": ErrorResponse, "description": "Operation not permitted"},
            404: {"model": ErrorResponse, "description": "Resource not found"},
            422: {"model": ErrorResponse, "description": "Invalid request"},
            503: {"model": ErrorResponse, "description": "Database unavailable"},
        },
    )


COMMAND_ERRORS = {
    400: {"model": ErrorResponse, "description": "Invalid operation parameters"},
    409: {"model": ErrorResponse, "description": "Current state conflicts with operation"},
    413: {"model": ErrorResponse, "description": "Request body too large"},
}


def hidden():
    return AuthError(404, "not_found", "Resource not found.")


def model_row(model, row):
    try:
        return model.model_validate(row)
    except ValidationError:
        raise AuthError(500, "internal_error", "Internal error.") from None


def one(work, model, sql, **params):
    row = work.execute(text(sql), params).mappings().one_or_none()
    if row is None:
        raise hidden()
    return model_row(model, row)


def command(work, model, sql, **params):
    row = work.execute(text(sql), params).mappings().one()
    return model_row(model, row)


def rows(work, model, sql, **params):
    return [model_row(model, row) for row in work.execute(text(sql), params).mappings()]


def offset_page(work, model, sql, query, **params):
    items = rows(work, model, sql + " LIMIT :limit OFFSET :offset", **params,
                 limit=query.limit + 1, offset=query.offset)
    more = len(items) > query.limit
    next_offset = query.offset + query.limit
    return Page[model](
        items=items[:query.limit], has_more=more,
        next_offset=next_offset if more and next_offset <= MAX_OFFSET else None,
    )


def visible_project(work, project_id):
    if work.execute(
        text("SELECT id FROM public.projects WHERE id=:id"), {"id": project_id},
    ).scalar_one_or_none() is None:
        raise hidden()
