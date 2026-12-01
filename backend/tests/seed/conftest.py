from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from app.core.config import Settings
from app.seed.loader import run_seed

PREFIX = "researchhub_seed_test_"
HEAD = "0011_finance_applications"


@dataclass(frozen=True)
class SeedDatabase:
    engine: sa.Engine
    settings: Settings

    @property
    def name(self):
        return self.settings.postgres_db

    def migrate(self, revision="head"):
        assert self.name.startswith(PREFIX)
        path = Path(__file__).resolve().parents[3] / "database/alembic.ini"
        config = Config(str(path))
        with self.engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, revision)

    def run(self, dataset, **options):
        return run_seed(self.engine, self.settings, self.name, dataset, **options)


@pytest.fixture
def seed_database(disposable_postgres):
    @contextmanager
    def create(*, migrate=True):
        with disposable_postgres(PREFIX) as engine:
            settings = Settings(postgres_db=engine.url.database)
            database = SeedDatabase(engine, settings)
            if migrate:
                database.migrate()
            yield database

    return create


@pytest.fixture
def migrated_db(seed_database):
    with seed_database() as database:
        yield database
