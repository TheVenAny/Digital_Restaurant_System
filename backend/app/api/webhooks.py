from __future__ import annotations

import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.integrations.payments import PaymentGateway, get_payment_gateway
from app.services.payments import process_payment_webhook

router = APIRouter(tags=["Orders"])


def _webhook_gateway(provider: str) -> PaymentGateway:
    configured_provider = os.getenv("PAYMENT_PROVIDER", "stripe").strip().lower()
    if provider != configured_provider:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment provider is not configured.",
        )

    webhook_secret = os.getenv("PAYMENT_WEBHOOK_SECRET")
    if provider == "stripe":
        webhook_secret = webhook_secret or os.getenv("STRIPE_WEBHOOK_SECRET")
    if not webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payment webhook verification is not configured.",
        )
    return get_payment_gateway(provider=provider, webhook_secret=webhook_secret)


@router.post(
    "/webhooks/payments/{provider}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Receive an authenticated payment-provider event",
)
async def receive_payment_webhook(
    provider: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    normalized_provider = provider.strip().lower()
    gateway = _webhook_gateway(normalized_provider)
    signature = request.headers.get("stripe-signature") if normalized_provider == "stripe" else None
    signature = signature or request.headers.get("x-payment-signature")
    if not signature:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment webhook signature is required.",
        )

    payload = await request.body()
    try:
        event = gateway.verify_webhook(payload, signature)
        processed = process_payment_webhook(
            db,
            provider=normalized_provider,
            event=event,
            gateway=gateway,
        )
        
        # If the webhook was successfully processed, commit and publish events
        if processed:
            db.commit()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
