"""Administrative projections and native commands on the authenticated transaction."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import Query, Request, Response
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes.auth import throttled
from app.auth.credentials import bounded_email, lookup, verify
from app.auth.errors import AuthError, database_error, invalid_request
from app.auth.passwords import bounded_password, hash_password
from app.auth.runtime import CREDENTIAL_ROLE, RuntimeIdentityError, check_identity
from app.auth.unit_of_work import AuthenticatedWork
from .contracts import ID, Input, Page, Projection, Reference, ResourcePath, SearchPage
from .observatory import AdminWork
from .query import COMMAND_ERRORS, offset_page, one, product_router, rows

router = product_router("administration")
RoleCode = Literal["admin", "student", "advisor", "coordinator", "evaluator", "auditor"]


class Account(Projection):
    id: ID
    display_name: str
    is_active: bool
    created_at: datetime
    roles: list[RoleCode]


class AccountsFilter(SearchPage):
    user_id: Reference | None = None
    is_active: bool | None = None
    role: RoleCode | None = None


class Role(Projection):
    id: ID
    code: RoleCode


class RoleCount(Projection):
    role: RoleCode
    accounts: int


class AdminSummary(Projection):
    accounts: int
    active_accounts: int
    active_admins: int
    role_counts: list[RoleCount]


class RoleChange(Input):
    role: RoleCode
    assigned: bool


class AccountStatus(Input):
    expected_active: bool
    is_active: bool


class PasswordChange(Input):
    email: str
    current_password: SecretStr
    new_password: SecretStr


class ChangeResult(Projection):
    changed: Literal[True] = True


@router.get("/admin/summary", operation_id="get_admin_summary")
def summary(work: AdminWork) -> AdminSummary:
    return one(work, AdminSummary, """
        WITH accounts AS MATERIALIZED (SELECT * FROM public.fn_admin_accounts()),
        distribution AS (
            SELECT role, count(*) AS accounts FROM accounts CROSS JOIN LATERAL unnest(roles) AS role
            GROUP BY role
        )
        SELECT count(*) AS accounts, count(*) FILTER (WHERE is_active) AS active_accounts,
               count(*) FILTER (WHERE is_active AND 'admin'=ANY(roles)) AS active_admins,
               (SELECT coalesce(json_agg(distribution ORDER BY role), '[]'::json) FROM distribution) AS role_counts
        FROM accounts
    """)


@router.get("/admin/users", operation_id="list_admin_accounts")
def accounts(work: AdminWork, query: Annotated[AccountsFilter, Query()]) -> Page[Account]:
    return offset_page(work, Account, """
        SELECT id,display_name,is_active,created_at,roles FROM public.fn_admin_accounts()
        WHERE (CAST(:q AS text) IS NULL OR position(lower(:q) IN lower(display_name))>0)
          AND (CAST(:user_id AS bigint) IS NULL OR id=:user_id)
          AND (CAST(:active AS boolean) IS NULL OR is_active=:active)
          AND (CAST(:role AS text) IS NULL OR :role=ANY(roles))
        ORDER BY id
    """, query, q=query.q, user_id=int(query.user_id) if query.user_id else None,
        active=query.is_active, role=query.role)


@router.get("/admin/users/{user_id}", operation_id="get_admin_account")
def account(work: AdminWork, user_id: ResourcePath) -> Account:
    return one(work, Account, "SELECT * FROM public.fn_admin_accounts() WHERE id=:id", id=int(user_id))


@router.get("/admin/roles", operation_id="list_admin_roles")
def roles(work: AdminWork) -> list[Role]:
    return rows(work, Role, """
        SELECT id,code FROM public.roles
        WHERE EXISTS (SELECT FROM public.fn_admin_accounts()) ORDER BY code
    """)


@router.post("/admin/users/{user_id}/roles", operation_id="set_admin_account_role", responses=COMMAND_ERRORS)
def set_role(work: AdminWork, user_id: ResourcePath, changes: RoleChange) -> ChangeResult:
    work.execute(text("CALL public.sp_admin_set_role(:id,:role,:assigned)"),
                 {"id": int(user_id), **changes.model_dump()})
    return ChangeResult()


@router.patch("/admin/users/{user_id}/status", operation_id="set_admin_account_status", responses=COMMAND_ERRORS)
def set_status(work: AdminWork, user_id: ResourcePath, changes: AccountStatus) -> ChangeResult:
    work.execute(text("CALL public.sp_admin_set_account_status(:id,:expected_active,:is_active)"),
                 {"id": int(user_id), **changes.model_dump()})
    return ChangeResult()


@router.post("/me/password", operation_id="change_own_password", responses=COMMAND_ERRORS | {429: {"description": "Try again later"}})
def change_password(work: AuthenticatedWork, changes: PasswordChange, request: Request,
                    response: Response) -> ChangeResult:
    before = changes.current_password.get_secret_value()
    after = changes.new_password.get_secret_value()
    if not bounded_email(changes.email) or not bounded_password(before) or not bounded_password(after):
        raise invalid_request()
    if len(after) < 12 or before == after:
        raise invalid_request()
    state = request.app.state
    gate = state.login_gate
    gate.record(request.client.host if request.client else "unknown")
    if not gate.slots.acquire(blocking=False):
        raise throttled()
    try:
        try:
            with state.credentials_engine.connect() as db:
                check_identity(db, CREDENTIAL_ROLE, check_acl=False)
                record = lookup(db, changes.email)
        except RuntimeIdentityError:
            raise AuthError(503, "database_unavailable", "Restricted database unavailable.") from None
        except SQLAlchemyError as error:
            raise database_error(error) from None
        if verify(record, before) != work.identity.id or record is None:
            raise AuthError(403, "forbidden", "Credential verification failed.")
        work.execute(text("CALL public.sp_change_own_password(:previous,:replacement)"),
                     {"previous": record.password_hash, "replacement": hash_password(after)})
    finally:
        gate.slots.release()
    response.headers["Cache-Control"] = "no-store"
    return ChangeResult()
