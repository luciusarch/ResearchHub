from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

router = APIRouter(prefix="/health", tags=["health"])


class Liveness(BaseModel):
    status: Literal["alive"] = "alive"


class Readiness(BaseModel):
    status: Literal["ready", "unavailable"]


@router.get("/live")
def live() -> Liveness:
    return Liveness()


@router.get(
    "/ready",
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": Readiness,
            "description": "Database unavailable",
        }
    },
)
def ready(request: Request, response: Response) -> Readiness:
    try:
        engines = [request.app.state.engine]
        credentials = getattr(request.app.state, "credentials_engine", None)
        if credentials is not None:
            engines.append(credentials)
        for engine in engines:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Readiness(status="unavailable")

    return Readiness(status="ready")
