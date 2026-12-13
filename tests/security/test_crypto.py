import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from app.modules.identity.crypto import (
    DUMMY,
    check_csrf,
    decode_access,
    digest,
    hash_password,
    issue_access,
    password_policy,
    pseudonym,
    require_live_session,
    verify_password,
)

KEY = secrets.token_hex(32)  # Disposable test material, never a deployed/default credential.


@pytest.fixture(scope="module")
def password_pair():
    password = secrets.token_urlsafe(24)
    return password, hash_password(password)


def test_real_scrypt_correct_wrong_password_and_salt(password_pair):
    password, encoded = password_pair
    assert encoded.startswith("scrypt$131072$8$1$")
    assert verify_password(password, encoded)
    assert not verify_password(password + "x", encoded)
    assert hash_password(password) != encoded
    assert password not in encoded


@pytest.mark.parametrize(
    "encoded",
    [
        "plaintext",
        "scrypt$1$1$1$00$00",
        "argon2$unavailable",
        "",
        "scrypt$131072$8$1$" + "zz" * 16 + "$" + "00" * 32,
    ],
)
def test_invalid_hash_fails_closed(encoded):
    assert not verify_password("a sufficiently long passphrase", encoded)


def test_unknown_account_uses_real_cost_dummy():
    assert not verify_password("a sufficiently long passphrase", DUMMY)


@pytest.mark.parametrize(
    "password", ["short", "a" * 15, "x" * 129, "password123456789", "test-only-placeholder"]
)
def test_password_policy(password):
    with pytest.raises(ValueError):
        password_policy(password)


def test_access_round_trip():
    uid, sid = uuid4(), uuid4()
    claims = decode_access(KEY, issue_access(KEY, uid, sid, 5))
    assert claims["sub"] == str(uid) and claims["sid"] == str(sid)
    assert claims["exp"] - claims["iat"] == 300
    assert "role" not in claims and "password" not in claims


def claims():
    now = datetime.now(UTC)
    return dict(
        sub=str(uuid4()),
        sid=str(uuid4()),
        jti=str(uuid4()),
        iss="risklens-api",
        aud="risklens-browser",
        iat=now,
        nbf=now,
        exp=now + timedelta(minutes=5),
    )


@pytest.mark.parametrize("field", ["exp", "iss", "aud", "sub", "sid", "jti", "iat", "nbf"])
def test_required_claims(field):
    payload = claims()
    del payload[field]
    with pytest.raises(ValueError):
        decode_access(KEY, jwt.encode(payload, KEY, algorithm="HS256"))


@pytest.mark.parametrize(
    "variant",
    [
        "expired",
        "future",
        "issuer",
        "audience",
        "signature",
        "algorithm",
        "none",
        "malformed_id",
        "wrong_id_type",
        "long_lifetime",
    ],
)
def test_invalid_tokens(variant):
    payload = claims()
    key = KEY
    algorithm = "HS256"
    if variant == "expired":
        payload["iat"] = payload["nbf"] = datetime.now(UTC) - timedelta(minutes=10)
        payload["exp"] = datetime.now(UTC) - timedelta(seconds=1)
    if variant == "future":
        payload["nbf"] = datetime.now(UTC) + timedelta(hours=1)
    if variant == "issuer":
        payload["iss"] = "attacker"
    if variant == "audience":
        payload["aud"] = "another-app"
    if variant == "signature":
        key = secrets.token_hex(48)
    if variant == "algorithm":
        algorithm = "HS384"
        key = secrets.token_hex(48)
    if variant == "none":
        algorithm = "none"
        key = ""
    if variant == "malformed_id":
        payload["sid"] = "../other-session"
    if variant == "wrong_id_type":
        payload["sid"] = 123
    if variant == "long_lifetime":
        payload["exp"] = datetime.now(UTC) + timedelta(hours=1)
    with pytest.raises(ValueError):
        decode_access(KEY, jwt.encode(payload, key, algorithm=algorithm))


@pytest.mark.parametrize("token", ["", "not.a.jwt", "x" * 4097, "Bearer stolen", "' OR 1=1 --"])
def test_malformed_tokens(token):
    with pytest.raises(ValueError):
        decode_access(KEY, token)


@pytest.mark.parametrize(
    "cookie,header",
    [
        ("", ""),
        ("real", "forged"),
        ("é", "é"),
        ("real", "é"),
        ("forged", "forged"),
        ("x" * 129, "x" * 129),
    ],
)
def test_csrf_rejected(cookie, header):
    with pytest.raises(PermissionError):
        check_csrf(digest("real"), cookie, header)


def test_csrf_bound_to_session():
    check_csrf(digest("real"), "real", "real")
    assert pseudonym(KEY, "account-a") != pseudonym(KEY, "account-b")


@pytest.mark.parametrize("revoked,offset", [(True, 60), (False, 0), (False, -1)])
def test_revoked_expired_sessions(revoked, offset):
    now = datetime.now(UTC)
    with pytest.raises(PermissionError):
        require_live_session(now if revoked else None, now + timedelta(seconds=offset), now)


def test_live_session():
    now = datetime.now(UTC)
    require_live_session(None, now + timedelta(seconds=1), now)


@pytest.mark.parametrize("password", ["SafeTesting12345", "abcd1234" * 16])
def test_password_policy_inclusive_length_boundaries(password):
    password_policy(password)
