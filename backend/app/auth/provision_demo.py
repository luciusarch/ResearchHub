"""Create one synthetic student in an explicitly selected disposable local database."""

import argparse
from getpass import GetPassWarning, getpass
import os
import re
import warnings

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.auth.passwords import bounded_password, hash_password
from app.core.config import Settings
from app.db.session import build_engine
from app.seed.loader import LOCAL_HOSTS


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    options = parser.parse_args()
    settings = Settings()
    if (
        settings.app_env not in {"development", "testing"}
        or settings.postgres_host not in LOCAL_HOSTS
        or any(os.environ.get(key) for key in ("PGHOSTADDR", "PGSERVICE"))
        or options.database != settings.postgres_db
        or re.fullmatch(r"researchhub_auth_demo_[a-z0-9_]{1,32}", options.database) is None
    ):
        parser.error("Select a local disposable researchhub_auth_demo_ database explicitly.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("Synthetic student password: ")
            if not bounded_password(password) or len(password) < 12:
                parser.error("Use 12 or more characters and at most 1024 UTF-8 bytes.")
            if password != getpass("Repeat synthetic student password: "):
                parser.error("Passwords differ.")
    except (GetPassWarning, EOFError):
        parser.error("Use a terminal that supports hidden password input.")
    encoded = hash_password(password)
    engine = build_engine(settings)
    try:
        with engine.begin() as db:
            if db.scalar(text("SELECT pg_catalog.current_database()")) != options.database:
                parser.error("Connected database does not match the explicit target.")
            user_id = db.scalar(text("""
                INSERT INTO public.users (email, display_name, password_hash, is_active, created_at)
                VALUES ('auth-demo@example.invalid', 'Synthetic Demo Student', :encoded, true, pg_catalog.clock_timestamp())
                RETURNING id
            """), {"encoded": encoded})
            db.execute(text("INSERT INTO public.roles (code) VALUES ('student') ON CONFLICT (code) DO NOTHING"))
            role_id = db.execute(text("SELECT id FROM public.roles WHERE code = 'student'")).scalar_one()
            db.execute(text("INSERT INTO public.user_roles (user_id, role_id) VALUES (:user, :role)"),
                       {"user": user_id, "role": role_id})
    except SQLAlchemyError:
        parser.exit(1, "Could not provision the synthetic student. Check the target migration, roles and account uniqueness.\n")
    finally:
        engine.dispose()
    print(f"Provisioned synthetic student {user_id} (auth-demo@example.invalid).")


if __name__ == "__main__":
    main()
