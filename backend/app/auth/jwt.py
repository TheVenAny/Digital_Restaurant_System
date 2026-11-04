from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError


@dataclass(frozen=True, slots=True)
class AuthIdentity:
    subject: str
    claims: dict[str, Any]


@dataclass(frozen=True, slots=True)
class JwtSettings:
    secret: str
    issuer: str
    audience: str

    @classmethod
    def from_environment(cls) -> JwtSettings:
        secret = os.getenv("JWT_SECRET", "")
        issuer = os.getenv("JWT_ISSUER", "")
        audience = os.getenv("JWT_AUDIENCE", "")
        if len(secret.encode("utf-8")) < 32 or not issuer or not audience:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is not configured.",
            )
        return cls(secret=secret, issuer=issuer, audience=audience)


bearer_scheme = HTTPBearer(auto_error=False)


def decode_access_token(token: str, settings: JwtSettings) -> AuthIdentity:
    try:
        claims = jwt.decode(
            token,
            settings.secret,
            algorithms=["HS256"],
            issuer=settings.issuer,
            audience=settings.audience,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return AuthIdentity(subject=subject, claims=claims)


def get_current_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthIdentity:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_access_token(credentials.credentials, JwtSettings.from_environment())
