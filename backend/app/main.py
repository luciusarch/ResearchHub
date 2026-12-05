from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.api.product import administration, analytics, applications, finance, library, mentor, observatory, opportunities, projects, recommendations, reports, tasks
from app.api.routes import auth, health
from app.auth.errors import AuthError, invalid_request
from app.auth.runtime import BUSINESS_ROLE, CREDENTIAL_ROLE, RuntimeIdentityError, initialize
from app.auth.tokens import AccessTokens, signing_key
from app.core.config import Settings
from app.db.session import build_engine


def _token_service(settings: Settings) -> AccessTokens | None:
    if not settings.auth_enabled:
        if settings.app_env == "production":
            raise ValueError("Production API requires the restricted rh_app database login and authentication.")
        return None
    if settings.postgres_user != BUSINESS_ROLE:
        raise ValueError("Authentication requires the restricted rh_app database login.")
    if settings.auth_signing_key is None or settings.auth_credentials_password is None:
        raise ValueError("Authentication requires separately supplied signing and credential-reader secrets.")
    app_password = settings.postgres_password.get_secret_value()
    reader_password = settings.auth_credentials_password.get_secret_value()
    if not reader_password or not app_password or reader_password == app_password:
        raise ValueError("Database identities require distinct credentials.")
    if settings.app_env == "production" and any(
        len(value) < 24 or len(set(value)) < 10 for value in (app_password, reader_password)
    ):
        raise ValueError("Production requires independently generated database credentials.")
    for origin in settings.allowed_origins:
        url = urlsplit(origin)
        schemes = {"https"} if settings.app_env == "production" else {"http", "https"}
        if (
            "*" in origin or url.scheme not in schemes or not url.hostname or url.path
            or url.query or url.fragment or url.username or url.password
        ):
            raise ValueError("Authentication requires explicit browser origins.")
    return AccessTokens(signing_key(settings.auth_signing_key.get_secret_value()),
                        settings.auth_access_seconds, settings.auth_clock_skew_seconds)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()
    tokens = _token_service(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engines = [build_engine(settings)]
        app.state.engine = engines[0]
        try:
            if tokens is not None:
                reader = settings.model_copy(update={
                    "postgres_user": CREDENTIAL_ROLE,
                    "postgres_password": settings.auth_credentials_password,
                })
                engines.append(build_engine(reader))
                app.state.credentials_engine = engines[1]
                app.state.tokens = tokens
                app.state.login_gate = auth.LoginGate()
                try:
                    await run_in_threadpool(initialize, app.state.engine, BUSINESS_ROLE)
                    await run_in_threadpool(initialize, app.state.credentials_engine, CREDENTIAL_ROLE)
                except (RuntimeIdentityError, SQLAlchemyError):
                    raise RuntimeError("Required restricted PostgreSQL authentication connections unavailable.") from None
            yield
        finally:
            for engine in reversed(engines):
                engine.dispose()

    app = FastAPI(title="ResearchHub", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PATCH"] if tokens is not None else ["GET"],
        allow_headers=["Authorization", "Content-Type"] if tokens is not None else [],
    )
    app.include_router(health.router)
    if tokens is not None:
        app.include_router(auth.router)
        app.include_router(projects.router)
        app.include_router(opportunities.router)
        app.include_router(tasks.router)
        app.include_router(applications.router)
        app.include_router(finance.router)
        app.include_router(reports.router)
        app.include_router(analytics.router)
        app.include_router(administration.router)
        app.include_router(observatory.router)
        app.include_router(library.router)
        app.include_router(mentor.router)
        app.include_router(recommendations.router)

    @app.exception_handler(AuthError)
    async def safe_error(_request: Request, exc: AuthError) -> JSONResponse:
        return JSONResponse({"code": exc.code, "message": exc.message}, exc.status, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def safe_validation(request: Request, _exc: RequestValidationError) -> JSONResponse:
        return await safe_error(request, invalid_request())

    @app.get("/api/v1/info", tags=["metadata"])
    def info() -> dict[str, str]:
        return {"name": app.title, "version": app.version}

    return app
