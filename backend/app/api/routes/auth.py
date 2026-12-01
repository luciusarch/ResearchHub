import logging
from collections import OrderedDict
from threading import BoundedSemaphore, Lock
from time import monotonic
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.auth.credentials import bounded_email, lookup, verify
from app.auth.errors import AuthError, database_error, invalid_request, unauthorized
from app.auth.passwords import bounded_password
from app.auth.runtime import CREDENTIAL_ROLE, RuntimeIdentityError, check_identity
from app.auth.unit_of_work import AuthenticatedWork, Identity

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
log = logging.getLogger("uvicorn.error.researchhub.auth")
MAX_LOGIN_BODY = 8192


class LoginInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    email: str
    password: SecretStr


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


def throttled() -> AuthError:
    return AuthError(429, "login_throttled", "Try again later.", {"Retry-After": "60"})


class LoginGate:
    """Bound active verification and rate-limit each immediate network peer."""

    window = 60
    attempts = 10
    capacity = 1024

    def __init__(self):
        self._lock = Lock()
        self._peers: OrderedDict[str, tuple[float, int]] = OrderedDict()
        self.slots = BoundedSemaphore(2)

    def record(self, peer: str) -> None:
        with self._lock:
            now = monotonic()
            while self._peers and next(iter(self._peers.values()))[0] + self.window <= now:
                self._peers.popitem(last=False)
            current = self._peers.get(peer)
            if current is None:
                if len(self._peers) == self.capacity:
                    raise throttled()
                self._peers[peer] = (now, 1)
            elif current[1] >= self.attempts:
                raise throttled()
            else:
                self._peers[peer] = (current[0], current[1] + 1)


async def parse_login(request: Request) -> LoginInput:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise invalid_request()
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_LOGIN_BODY:
            raise AuthError(413, "request_too_large", "Request body too large.")
        body.extend(chunk)
    try:
        data = LoginInput.model_validate_json(body)
    except ValidationError:
        raise invalid_request() from None
    if not bounded_email(data.email) or not bounded_password(data.password.get_secret_value()):
        raise invalid_request()
    return data


def authenticate(request: Request, data: LoginInput) -> AccessTokenResponse:
    state = request.app.state
    try:
        with state.credentials_engine.connect() as db:
            check_identity(db, CREDENTIAL_ROLE, check_acl=False)
            record = lookup(db, data.email)
    except RuntimeIdentityError:
        raise AuthError(503, "database_unavailable", "Restricted database unavailable.") from None
    except SQLAlchemyError as error:
        raise database_error(error) from None
    subject = verify(record, data.password.get_secret_value())
    if subject is None:
        log.info("auth_login_rejected")
        raise unauthorized()
    log.info("auth_login_accepted")
    return AccessTokenResponse(access_token=state.tokens.issue(subject), expires_in=state.tokens.lifetime)


@router.post("/login", openapi_extra={"requestBody": {"required": True, "content": {
    "application/json": {"schema": LoginInput.model_json_schema()}
}}})
async def login(request: Request, response: Response) -> AccessTokenResponse:
    gate = request.app.state.login_gate
    gate.record(request.client.host if request.client else "unknown")
    data = await parse_login(request)
    if not gate.slots.acquire(blocking=False):
        raise throttled()
    try:
        response.headers["Cache-Control"] = "no-store"
        return await run_in_threadpool(authenticate, request, data)
    finally:
        gate.slots.release()


@router.get("/me")
def me(work: AuthenticatedWork, response: Response) -> Identity:
    response.headers["Cache-Control"] = "no-store"
    return work.identity
