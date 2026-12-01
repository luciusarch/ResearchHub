from dataclasses import dataclass, field

from sqlalchemy import Connection, text

from app.auth.passwords import verify_password


@dataclass(frozen=True)
class Credential:
    user_id: int
    password_hash: str = field(repr=False)


def bounded_email(value: str) -> bool:
    if not value.strip(" ") or any(ord(char) < 32 or ord(char) == 127 for char in value):
        return False
    try:
        return len(value.encode("utf-8")) <= 320
    except UnicodeError:
        return False


def lookup(connection: Connection, email: str) -> Credential | None:
    if not bounded_email(email):
        return None
    row = connection.execute(
        text("SELECT user_id, password_hash FROM rh_login.lookup_credential(:email)"),
        {"email": email},
    ).one_or_none()
    return Credential(row.user_id, row.password_hash) if row is not None else None


def verify(credential: Credential | None, password: str) -> int | None:
    encoded = credential.password_hash if credential else None
    if not verify_password(encoded, password) or credential is None:
        return None
    return credential.user_id
