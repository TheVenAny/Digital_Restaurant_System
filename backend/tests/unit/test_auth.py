from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException, status

from app.auth import (
    AuthIdentity,
    JwtSettings,
    LocationGrant,
    authorize_location,
    decode_access_token,
)

SETTINGS = JwtSettings(
    secret="test-secret-with-at-least-64-bytes-long-for-hmac-algorithm-tests",
    issuer="https://identity.example.test",
    audience="restaurant-api",
)


def _token(**overrides: object) -> str:
    now = datetime.now(timezone.utc)
    claims: dict[str, object] = {
        "sub": "staff-123",
        "iss": SETTINGS.issuer,
        "aud": SETTINGS.audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    claims.update(overrides)
    return jwt.encode(claims, SETTINGS.secret, algorithm="HS256")


def test_decode_access_token_validates_signed_identity() -> None:
    identity = decode_access_token(_token(), SETTINGS)
    assert identity == AuthIdentity(subject="staff-123", claims=identity.claims)


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        {"iss": "https://untrusted.example.test"},
        {"aud": "another-api"},
        {"sub": ""},
        {"exp": None},
    ],
)
def test_decode_access_token_rejects_invalid_claims(overrides: dict[str, object]) -> None:
    with pytest.raises(HTTPException) as error:
        decode_access_token(_token(**overrides), SETTINGS)
    assert error.value.status_code == status.HTTP_401_UNAUTHORIZED


def test_decode_access_token_rejects_non_hs256_algorithm() -> None:
    token = jwt.encode(
        {
            "sub": "staff-123",
            "iss": SETTINGS.issuer,
            "aud": SETTINGS.audience,
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        SETTINGS.secret,
        algorithm="HS384",
    )
    with pytest.raises(HTTPException) as error:
        decode_access_token(token, SETTINGS)
    assert error.value.status_code == status.HTTP_401_UNAUTHORIZED


def test_jwt_settings_fail_closed_when_environment_is_incomplete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.setenv("JWT_ISSUER", SETTINGS.issuer)
    monkeypatch.setenv("JWT_AUDIENCE", SETTINGS.audience)
    with pytest.raises(HTTPException) as error:
        JwtSettings.from_environment()
    assert error.value.status_code == status.HTTP_503_SERVICE_UNAVAILABLE


def test_authorize_location_checks_live_role_permissions_and_location() -> None:
    class Backend:
        def __init__(self) -> None:
            self.lookups: list[tuple[str, str]] = []
            self.grants = {
                "location-a": LocationGrant(
                    role="manager", permissions=frozenset({"menu.manage"})
                ),
                "location-b": LocationGrant(
                    role="staff", permissions=frozenset({"order.update"})
                ),
            }

        async def get_location_grant(
            self, subject: str, location_id: str
        ) -> LocationGrant | None:
            self.lookups.append((subject, location_id))
            return self.grants.get(location_id)

    backend = Backend()
    identity = AuthIdentity(subject="staff-123", claims={})

    async def check() -> None:
        assert (
            await authorize_location(identity, "location-a", "menu.manage", backend)
            is identity
        )
        with pytest.raises(HTTPException) as error:
            await authorize_location(identity, "location-b", "menu.manage", backend)
        assert error.value.status_code == status.HTTP_403_FORBIDDEN

        backend.grants["location-a"] = LocationGrant(
            role="staff", permissions=frozenset({"order.update"})
        )
        with pytest.raises(HTTPException) as error:
            await authorize_location(identity, "location-a", "menu.manage", backend)
        assert error.value.status_code == status.HTTP_403_FORBIDDEN

    asyncio.run(check())
    assert backend.lookups == [
        ("staff-123", "location-a"),
        ("staff-123", "location-b"),
        ("staff-123", "location-a"),
    ]
