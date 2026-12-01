from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class Settings(BaseSettings):
    app_env: Literal["development", "testing", "production"] = "development"
    postgres_db: str = "researchhub"
    postgres_user: str = "researchhub"
    postgres_password: SecretStr
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_pool_size: int = Field(default=5, ge=1, le=20)
    postgres_max_overflow: int = Field(default=2, ge=0, le=10)
    auth_enabled: bool = False
    auth_signing_key: SecretStr | None = None
    auth_credentials_password: SecretStr | None = None
    auth_access_seconds: int = Field(default=900, ge=60, le=1800)
    auth_clock_skew_seconds: int = Field(default=5, ge=0, le=15)
    allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )
