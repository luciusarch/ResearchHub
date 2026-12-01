import secrets

from argon2 import PasswordHasher

from app.auth.credentials import bounded_email
from app.auth.passwords import hash_password, needs_rehash, verify_password


def test_argon2id_preserves_whitespace_and_detects_rehash():
    password = f" {secrets.token_urlsafe()} "
    encoded = hash_password(password)
    assert encoded.startswith("$argon2id$v=19$m=65536,t=3,p=1$")
    assert verify_password(encoded, password)
    assert not verify_password(encoded, password.strip())
    assert not needs_rehash(encoded)
    previous = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1).hash(password)
    assert verify_password(previous, password) and needs_rehash(previous)


def test_invalid_hashes_and_byte_bounds():
    password = secrets.token_urlsafe()
    assert not verify_password(None, password)
    assert not verify_password("synthetic_seed_no_password", password)
    assert not verify_password("$argon2id$invalid", password)
    assert not verify_password(hash_password(password), "ö" * 513)
    assert bounded_email("  Synthetic@example.invalid  ")
    assert not bounded_email("x\x00@example.invalid")
    assert not bounded_email("ö" * 161)
