from alembic import context

from app.core.config import Settings
from app.db import models  # noqa: F401 - register mapped tables
from app.db.session import Base, build_engine


def run_migrations() -> None:
    if connection := context.config.attributes.get("connection"):
        run_on_connection(connection)
        return

    settings = Settings()
    if context.is_offline_mode():
        context.configure(url=settings.database_url, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = build_engine(settings)
    try:
        with engine.connect() as connection:
            run_on_connection(connection)
    finally:
        engine.dispose()


def run_on_connection(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_server_default=True)
    with context.begin_transaction():
        context.run_migrations()


run_migrations()
