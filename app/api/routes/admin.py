"""
Admin API routes.

Provides token generation for authenticated administrators.
"""

import logging

from fastapi import APIRouter

from app.api.schemas.auth import TokenRequest, TokenResponse
from app.auth.jwt import create_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/token", response_model=TokenResponse)
async def generate_token(body: TokenRequest) -> TokenResponse:
    """
    Generate a new JWT access token.

    This endpoint is protected by JWTAuthMiddleware — you must
    already have a valid token to create additional tokens.
    Bootstrap the first token using ``scripts/generate_token.py``.
    """
    hours = body.hours or 24
    token = create_token(subject=body.subject, hours=hours)

    logger.info("Admin token generated for subject=%s, hours=%d", body.subject, hours)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_hours=hours,
    )
