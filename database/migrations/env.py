from alembic import context

from app.core.config import Settings
from app.db.session import Base, build_engine

settings = Settings()


def run_migrations() -> None:
    if context.is_offline_mode():
        context.configure(url=settings.database_url, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = build_engine(settings)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
