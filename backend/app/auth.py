"""Password hashing and session tokens."""

from datetime import UTC, datetime, timedelta
from functools import lru_cache

import bcrypt
import jwt

from core.config import get_settings

# bcrypt ignores everything after this many bytes, so longer passwords are refused.
BCRYPT_MAX_BYTES = 72


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)
    return bcrypt.hashpw(password.encode(), salt).decode()


@lru_cache
def _dummy_hash() -> str:
    return hash_password("no-such-user")


def verify_password(password: str, password_hash: str | None) -> bool:
    """Pass None for an unknown user: it costs the same time, so emails cannot be probed."""
    encoded = password.encode()
    if len(encoded) > BCRYPT_MAX_BYTES:
        return False
    matches = bcrypt.checkpw(encoded, (password_hash or _dummy_hash()).encode())
    return matches and password_hash is not None


def jwt_secret() -> str:
    settings = get_settings()
    secret = settings.jwt_secret.get_secret_value()
    if len(secret) < settings.jwt_secret_min_length:
        raise RuntimeError(
            f"DOPPEL_JWT_SECRET must be set to at least {settings.jwt_secret_min_length} characters"
        )
    return secret


def create_token(user_id: int) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_ttl_minutes),
    }
    return jwt.encode(claims, jwt_secret(), algorithm=settings.jwt_algorithm)


def read_token(token: str) -> int | None:
    """The user id in a valid, unexpired token, else None."""
    try:
        claims = jwt.decode(
            token,
            jwt_secret(),
            algorithms=[get_settings().jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
