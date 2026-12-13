"""Established platform scrypt and PyJWT; no bespoke signing algorithm."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore
from typing import Any
from uuid import UUID, uuid4

import jwt

HASH_SLOTS = BoundedSemaphore(2)
PREFIX = "scrypt$131072$8$1"
DUMMY = PREFIX + "$" + "00" * 16 + "$" + "00" * 32


def password_policy(password: str) -> None:
    if not 15 <= len(password) <= 128 or len(password.encode()) > 512:
        raise ValueError("Password must contain 15 to 128 characters")
    if (
        password.casefold()
        in {
            "password123456789",
            "changeme123456789",
            "risklens123456789",
            "admin123456789012",
            "test-only-placeholder",
        }
        or len(set(password)) < 5
    ):
        raise ValueError("Choose a non-default password")


def _derive(password: str, salt: bytes) -> bytes:
    with HASH_SLOTS:
        return hashlib.scrypt(
            password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=256 * 1024 * 1024, dklen=32
        )


def hash_password(password: str) -> str:
    password_policy(password)
    salt = secrets.token_bytes(16)
    return f"{PREFIX}${salt.hex()}${_derive(password, salt).hex()}"


def verify_password(password: str, encoded: str) -> bool:
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        return False
    try:
        prefix, n, r, p, salt, expected = encoded.split("$")
        if "$".join((prefix, n, r, p)) != PREFIX or len(salt) != 32 or len(expected) != 64:
            return False
        return hmac.compare_digest(_derive(password, bytes.fromhex(salt)), bytes.fromhex(expected))
    except (ValueError, TypeError):
        return False


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def pseudonym(key: str, value: str) -> str:
    return hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()


def issue_access(key: str, user_id: UUID, session_id: UUID, minutes: int) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "jti": str(uuid4()),
            "iss": "risklens-api",
            "aud": "risklens-browser",
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(minutes=minutes),
        },
        key,
        algorithm="HS256",
    )


def decode_access(key: str, token: str) -> dict[str, Any]:
    if not token or len(token) > 4096:
        raise ValueError("Invalid access token")
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["HS256"],
            audience="risklens-browser",
            issuer="risklens-api",
            options={"require": ["sub", "sid", "jti", "iat", "nbf", "exp", "iss", "aud"]},
        )
        for field in ("sub", "sid", "jti"):
            if not isinstance(claims[field], str):
                raise ValueError("Invalid identifier")
            UUID(claims[field])
        if claims["exp"] - claims["iat"] > 900 or claims["exp"] <= claims["iat"]:
            raise ValueError("Invalid lifetime")
        return claims
    except (jwt.PyJWTError, ValueError, TypeError, KeyError) as exc:
        raise ValueError("Invalid access token") from exc


def check_csrf(expected_hash: str, cookie: str, header: str) -> None:
    if (
        not cookie
        or len(cookie) > 128
        or len(header) > 128
        or not hmac.compare_digest(cookie.encode(), header.encode())
    ):
        raise PermissionError("CSRF check failed")
    if not hmac.compare_digest(expected_hash, digest(cookie)):
        raise PermissionError("CSRF check failed")


def require_live_session(revoked_at: datetime | None, expires_at: datetime, now: datetime) -> None:
    if revoked_at is not None or expires_at <= now:
        raise PermissionError("Session unavailable")
