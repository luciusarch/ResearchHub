"""HTTP-facing errors containing only public details."""

from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError, TimeoutError


class AuthError(Exception):
    def __init__(self, status: int, code: str, message: str, headers: dict[str, str] | None = None):
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.headers = {"Cache-Control": "no-store", **(headers or {})}


def unauthorized() -> AuthError:
    return AuthError(401, "invalid_credentials", "Authentication required or credentials invalid.",
                     {"WWW-Authenticate": "Bearer"})


def invalid_request() -> AuthError:
    return AuthError(422, "invalid_request", "Invalid request fields.")


BUSINESS_ERRORS = {
    "42501": (403, "forbidden", "Operation not permitted."),
    "P0002": (404, "not_found", "Resource not found."),
    "23505": (409, "conflict", "Operation conflicts with existing data."),
    "P2001": (409, "conflict", "Operation conflicts with current state."),
    "22023": (400, "invalid_operation", "Invalid operation parameters."),
    "23514": (422, "invalid_state", "Operation violates a data rule."),
    "40001": (409, "transaction_conflict", "The transaction did not complete."),
    "55P03": (503, "database_unavailable", "Required database temporarily unavailable."),
    "57014": (503, "database_unavailable", "Required database temporarily unavailable."),
    "40P01": (409, "transaction_conflict", "The transaction did not complete."),
}


def database_error(error: SQLAlchemyError, *, business: bool = False) -> AuthError:
    state = getattr(error.orig, "sqlstate", None) if isinstance(error, DBAPIError) else None
    if business and state in BUSINESS_ERRORS:
        return AuthError(*BUSINESS_ERRORS[state])
    if (
        isinstance(error, (OperationalError, TimeoutError))
        or isinstance(error, DBAPIError) and error.connection_invalidated
    ):
        return AuthError(503, "database_unavailable", "Required database unavailable.")
    return AuthError(500, "internal_error", "Internal error.")
