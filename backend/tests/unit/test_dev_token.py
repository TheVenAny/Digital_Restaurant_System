from __future__ import annotations

from datetime import timedelta

import pytest

from app.auth.jwt import JwtSettings, decode_access_token
from app.dev_token import (
    create_acceptance_customer_token,
    create_acceptance_manager_token,
)


def test_acceptance_manager_token_matches_seeded_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("JWT_SECRET", "test-secret-that-is-at-least-thirty-two-bytes")
    monkeypatch.setenv("JWT_ISSUER", "test-issuer")
    monkeypatch.setenv("JWT_AUDIENCE", "test-audience")

    token = create_acceptance_manager_token(lifetime=timedelta(minutes=5))
    identity = decode_access_token(token, JwtSettings.from_environment())

    assert identity.subject == "acceptance-manager"
    assert identity.claims["role"] == "manager"
    assert identity.claims["locationIds"] == [
        "downtown-restaurant",
        "main-truck",
        "riverfront-truck",
    ]

    customer_token = create_acceptance_customer_token(lifetime=timedelta(minutes=5))
    customer = decode_access_token(customer_token, JwtSettings.from_environment())
    assert customer.subject == "acceptance-customer"
    assert customer.claims["role"] == "customer"


def test_acceptance_manager_token_is_disabled_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")

    with pytest.raises(RuntimeError, match="disabled outside development and test"):
        create_acceptance_manager_token()
