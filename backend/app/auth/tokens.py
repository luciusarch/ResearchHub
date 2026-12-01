"""Issue and validate short-lived, audience-bound access tokens."""

from base64 import urlsafe_b64decode, urlsafe_b64encode
from dataclasses import dataclass, field
import re
from time import time

import jwt

MAX_SUBJECT = 9223372036854775807
MAX_TOKEN_LENGTH = 2048
ALGORITHM = "HS256"
TYPE = "at+jwt"
ISSUER = "researchhub"
AUDIENCE = "researchhub-api"


class InvalidToken(ValueError):
    pass


def signing_key(encoded: str) -> bytes:
    if re.fullmatch(r"[A-Za-z0-9_-]{43}", encoded) is None:
        raise ValueError("Supply an externally generated base64url 32-byte signing key.")
    key = urlsafe_b64decode(encoded + "=")
    if urlsafe_b64encode(key).decode("ascii").rstrip("=") != encoded or len(set(key)) < 16:
        raise ValueError("Supply an externally generated base64url 32-byte signing key.")
    return key


@dataclass(frozen=True)
class AccessTokens:
    key: bytes = field(repr=False)
    lifetime: int = 900
    leeway: int = 5

    def issue(self, user_id: int) -> str:
        if type(user_id) is not int or not 1 <= user_id <= MAX_SUBJECT:
            raise ValueError("Invalid account id")
        now = int(time())
        return jwt.encode({
            "iss": ISSUER, "aud": AUDIENCE, "sub": str(user_id),
            "iat": now, "nbf": now, "exp": now + self.lifetime, "token_use": "access",
        }, self.key, algorithm=ALGORITHM, headers={"typ": TYPE})

    def subject(self, token: str) -> int:
        if len(token) > MAX_TOKEN_LENGTH or not token:
            raise InvalidToken()
        try:
            decoded = jwt.decode_complete(
                token, self.key, algorithms=[ALGORITHM], issuer=ISSUER, audience=AUDIENCE,
                leeway=self.leeway, options={
                    "require": ["iss", "aud", "sub", "iat", "nbf", "exp", "token_use"],
                    "strict_aud": True,
                },
            )
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError, RecursionError):
            raise InvalidToken() from None
        payload = decoded["payload"]
        if decoded["header"].get("typ") != TYPE or payload["token_use"] != "access":
            raise InvalidToken()
        iat, nbf, exp = (payload[k] for k in ("iat", "nbf", "exp"))
        if (
            any(type(value) is not int for value in (iat, nbf, exp))
            or not 0 < iat <= nbf < exp <= iat + self.lifetime
        ):
            raise InvalidToken()
        subject = payload["sub"]
        if not isinstance(subject, str) or re.fullmatch(r"[1-9][0-9]{0,18}", subject) is None:
            raise InvalidToken()
        value = int(subject)
        if value > MAX_SUBJECT:
            raise InvalidToken()
        return value
