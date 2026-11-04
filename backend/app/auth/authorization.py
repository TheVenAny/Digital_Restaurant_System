from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from fastapi import Depends, HTTPException, Request, status

from .jwt import AuthIdentity, get_current_identity


@dataclass(frozen=True, slots=True)
class LocationGrant:
    role: str
    permissions: frozenset[str]


class AuthorizationBackend(Protocol):
    async def get_location_grant(
        self, subject: str, location_id: str
    ) -> LocationGrant | None:
        """Resolve the current active location assignment and its role permissions.

        Implementations must read current authorization state rather than trust role
        or location claims cached in the bearer token.
        """


async def get_authorization_backend(request: Request) -> AuthorizationBackend:
    backend = getattr(request.app.state, "authorization_backend", None)
    if backend is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authorization service is not configured.",
        )
    return backend


async def authorize_location(
    identity: AuthIdentity,
    location_id: str,
    permission: str,
    backend: AuthorizationBackend,
) -> AuthIdentity:
    grant = await backend.get_location_grant(identity.subject, location_id)
    if grant is None or not grant.role.strip() or permission not in grant.permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The requested operation is not permitted for this location.",
        )
    return identity


def require_location_permission(
    permission: str, *, location_param: str = "locationId"
) -> Callable[..., Awaitable[AuthIdentity]]:
    if not permission or not permission.strip():
        raise ValueError("A permission name is required.")
    if not location_param or not location_param.strip():
        raise ValueError("A location parameter name is required.")

    async def dependency(
        request: Request,
        identity: AuthIdentity = Depends(get_current_identity),
        backend: AuthorizationBackend = Depends(get_authorization_backend),
    ) -> AuthIdentity:
        location_id = request.path_params.get(location_param)
        if location_id is None:
            location_id = request.query_params.get(location_param)
        if not isinstance(location_id, str) or not location_id.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A {location_param} is required for authorization.",
            )
        return await authorize_location(identity, location_id, permission, backend)

    return dependency
