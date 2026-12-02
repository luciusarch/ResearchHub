"""Bind a validated actor on the physical connection that executes business SQL."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import Connection, text
from sqlalchemy.exc import SQLAlchemyError

from app.auth.errors import AuthError, database_error, unauthorized
from app.auth.runtime import BUSINESS_ROLE, RuntimeIdentityError, check_identity
from app.auth.tokens import InvalidToken


class Identity(BaseModel):
    id: int
    display_name: str
    is_active: bool
    roles: list[str]


class UnitOfWork:
    def __init__(self, connection: Connection, identity: Identity):
        self._connection = connection
        self.identity = identity

    def execute(self, statement, parameters=None):
        return self._connection.execute(statement, parameters)

    def savepoint(self):
        return self._connection.begin_nested()


def bind_actor(db: Connection, subject: int) -> Identity:
    if not db.in_transaction():
        raise RuntimeIdentityError("Actor binding requires an open transaction.")
    check_identity(db, BUSINESS_ROLE, check_acl=False)
    if db.scalar(text("SELECT pg_catalog.current_setting('researchhub.actor_id', true)")) not in (None, ""):
        db.invalidate()
        raise RuntimeIdentityError("A pooled connection carried existing actor state.")
    db.execute(text("SELECT pg_catalog.set_config('researchhub.actor_id', :actor, true)"),
               {"actor": str(subject)})
    user = db.execute(text("""
        SELECT u.id, u.display_name, u.is_active,
               ARRAY(SELECT r.code FROM public.roles AS r
                     JOIN public.user_roles AS ur ON ur.role_id = r.id
                     WHERE ur.user_id = u.id ORDER BY r.code) AS roles
        FROM public.users AS u WHERE u.id = :subject AND u.is_active
    """), {"subject": subject}).mappings().one_or_none()
    if user is None:
        raise unauthorized()
    return Identity.model_validate(user)


bearer_scheme = HTTPBearer(auto_error=False, scheme_name="BearerAuth", bearerFormat="JWT")


def authenticated_work(
    request: Request, _documented_bearer: Annotated[HTTPAuthorizationCredentials | None, Security(bearer_scheme)],
) -> Iterator[UnitOfWork]:
    values = request.headers.getlist("authorization")
    if len(values) != 1:
        raise unauthorized()
    scheme, separator, encoded = values[0].partition(" ")
    if not separator or scheme.lower() != "bearer" or any(c.isspace() for c in encoded):
        raise unauthorized()
    try:
        subject = request.app.state.tokens.subject(encoded)
    except InvalidToken:
        raise unauthorized() from None
    business = False
    try:
        with request.app.state.engine.begin() as db:
            identity = bind_actor(db, subject)
            business = True
            yield UnitOfWork(db, identity)
    except RuntimeIdentityError:
        raise AuthError(503, "database_unavailable", "Restricted database unavailable.") from None
    except SQLAlchemyError as error:
        raise database_error(error, business=business) from None


AuthenticatedWork = Annotated[UnitOfWork, Depends(authenticated_work, scope="function")]
