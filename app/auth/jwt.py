"""
JWT token operations — single source of truth for all token handling.

Provides:
  - create_token: Create signed JWT tokens
  - decode_token: Decode and validate JWT tokens
  - Exception classes for JWT errors
"""

from datetime import datetime, timedelta, timezone

import logging
from jose import JWTError as JoseJWTError, jwt
from pydantic import BaseModel, Field

from app.config import settings

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Models
# ─────────────────────────────────────────────────────────────────────────────


class TokenData(BaseModel):
    """Decoded token data returned by decode_token()."""

    subject: str
    scopes: list[str] = Field(default_factory=list)
    expires_at: datetime
    issued_at: datetime


# ─────────────────────────────────────────────────────────────────────────────
# Exceptions
# ─────────────────────────────────────────────────────────────────────────────


class JWTAuthError(Exception):
    """Base exception for JWT-related errors."""

    pass


class TokenExpiredError(JWTAuthError):
    """Token has expired."""

    pass


class InvalidTokenError(JWTAuthError):
    """Token is invalid or malformed."""

    pass


# ─────────────────────────────────────────────────────────────────────────────
# Token Creation
# ─────────────────────────────────────────────────────────────────────────────


def create_token(
    subject: str,
    hours: int | None = None,
    scopes: list[str] | None = None,
) -> str:
    """
    Create a signed JWT token.

    Args:
        subject: Token subject (user or client identifier).
        hours: Token lifetime in hours. Defaults to 24.
        scopes: Optional list of authorized scopes.

    Returns:
        Encoded JWT token string.
    """
    now = datetime.now(timezone.utc)
    lifetime = timedelta(hours=hours or 24)

    payload: dict = {
        "sub": subject,
        "exp": now + lifetime,
        "iat": now,
    }

    if scopes:
        payload["scopes"] = scopes

    token: str = jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    logger.info(
        "Token created for subject=%s, expires_in_hours=%d",
        subject,
        hours or 24,
    )
    return token


# ─────────────────────────────────────────────────────────────────────────────
# Token Decoding
# ─────────────────────────────────────────────────────────────────────────────


def decode_token(token: str) -> TokenData:
    """
    Decode and validate a JWT token.

    Args:
        token: JWT token string

    Returns:
        TokenData with decoded information

    Raises:
        TokenExpiredError: If token has expired
        InvalidTokenError: If token is invalid or malformed
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
        )

        if "sub" not in payload:
            raise InvalidTokenError("Token missing required 'sub' claim")

        return TokenData(
            subject=payload["sub"],
            scopes=payload.get("scopes", []),
            expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
            issued_at=datetime.fromtimestamp(payload["iat"], tz=timezone.utc),
        )

    except JoseJWTError as e:
        error_msg = str(e)
        if "expired" in error_msg.lower():
            logger.warning("Token expired: %s", error_msg)
            raise TokenExpiredError("Token has expired") from e
        logger.warning("Invalid token: %s", error_msg)
        raise InvalidTokenError(f"Invalid token: {e}") from e
