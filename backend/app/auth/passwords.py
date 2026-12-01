"""Bounded Argon2id verification for database-backed credentials."""

from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MAX_PASSWORD_BYTES = 1024
PARAMETERS = PasswordHasher(
    time_cost=3, memory_cost=65536, parallelism=1, hash_len=32, salt_len=16, type=Type.ID,
)
# One valid Argon2id encoding of a randomly generated, discarded password.
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=1$9cKcHCb/gdKwaeYlS42j5Q$XJjVFNIrs8sxtdZoIG9lrhTHfPK4fQL+EHo/AbG2U1U"


def bounded_password(value: str) -> bool:
    try:
        return 1 <= len(value.encode("utf-8")) <= MAX_PASSWORD_BYTES
    except UnicodeError:
        return False


def hash_password(password: str) -> str:
    if not bounded_password(password):
        raise ValueError("Invalid password size")
    return PARAMETERS.hash(password)


def _supported(stored: str | None) -> bool:
    if not stored or len(stored) > 256:
        return False
    try:
        p = extract_parameters(stored)
    except (InvalidHashError, ValueError):
        return False
    return (
        p.type is Type.ID and p.version == 19 and p.parallelism == 1
        and 19456 <= p.memory_cost <= 65536 and 2 <= p.time_cost <= 3
        and p.hash_len == 32 and p.salt_len == 16
    )


def verify_password(stored: str | None, password: str) -> bool:
    if not bounded_password(password):
        return False
    supported = _supported(stored)
    try:
        ok = PARAMETERS.verify(stored if supported else DUMMY_HASH, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        if supported:
            verify_password(None, password)
        return False
    return supported and ok


def needs_rehash(stored: str) -> bool:
    return _supported(stored) and PARAMETERS.check_needs_rehash(stored)
