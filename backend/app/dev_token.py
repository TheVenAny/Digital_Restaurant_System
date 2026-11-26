"""Issue short-lived JWTs for the checked-in local acceptance fixture."""

from __future__ import annotations

import os
from argparse import ArgumentParser
from datetime import timedelta

import jwt

from app.acceptance_customer import ACCEPTANCE_CUSTOMER_ID
from app.auth.jwt import JwtSettings
from app.domain.common import utcnow

_ACCEPTANCE_LOCATIONS = ["downtown-restaurant", "main-truck", "riverfront-truck"]


def _create_acceptance_token(
    *, subject: str, claims: dict[str, object], lifetime: timedelta
) -> str:
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    if app_env not in {"development", "test"}:
        raise RuntimeError("Local acceptance tokens are disabled outside development and test.")

    settings = JwtSettings.from_environment()
    issued_at = utcnow()
    payload = {
        "sub": subject,
        "iat": issued_at,
        "exp": issued_at + lifetime,
        "iss": settings.issuer,
        "aud": settings.audience,
        **claims,
    }
    return jwt.encode(payload, settings.secret, algorithm="HS256")


def create_acceptance_manager_token(*, lifetime: timedelta = timedelta(hours=8)) -> str:
    """Create an access token for the manager seeded by ``app.seed_data``."""
    return _create_acceptance_token(
        subject="acceptance-manager",
        claims={"role": "manager", "locationIds": _ACCEPTANCE_LOCATIONS},
        lifetime=lifetime,
    )


def create_acceptance_customer_token(*, lifetime: timedelta = timedelta(hours=8)) -> str:
    """Create an access token for the local acceptance customer."""
    return _create_acceptance_token(
        subject=ACCEPTANCE_CUSTOMER_ID,
        claims={"role": "customer"},
        lifetime=lifetime,
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--identity",
        choices=("manager", "customer"),
        default="manager",
        help="Local acceptance identity to issue (default: manager).",
    )
    args = parser.parse_args()
    token = (
        create_acceptance_customer_token()
        if args.identity == "customer"
        else create_acceptance_manager_token()
    )
    print(token)


if __name__ == "__main__":
    main()
