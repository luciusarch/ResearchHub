from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health
from app.core.config import Settings
from app.db.session import build_engine


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()
    if settings.app_env == "production" and settings.postgres_user != "rh_app":
        raise ValueError("Production API requires the restricted rh_app database login.")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = build_engine(settings)
        app.state.engine = engine
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="ResearchHub", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET"],
    )
    app.include_router(health.router)

    @app.get("/api/v1/info", tags=["metadata"])
    def info() -> dict[str, str]:
        return {"name": app.title, "version": app.version}

    return app
