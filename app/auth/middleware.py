"""
JWT authentication middleware for FastAPI.

Provides JWTAuthMiddleware — a Starlette middleware that enforces
Bearer token authentication on all non-public paths.

Token creation and decoding logic lives in app.auth.jwt (single source of truth).
"""

import logging

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.auth.jwt import InvalidTokenError, TokenExpiredError, decode_token

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Public Paths (skip authentication)
# ─────────────────────────────────────────────────────────────────────────────

PUBLIC_PATHS: frozenset[str] = frozenset({
    "/",
    "/health",
    "/ready",
    "/docs",
    "/openapi.json",
    "/redoc",
})


def _is_public_path(path: str) -> bool:
    """Check if a request path is public (no auth required)."""
    return path.rstrip("/") in PUBLIC_PATHS or path in PUBLIC_PATHS


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _get_client_ip(request: Request) -> str:
    """Extract client IP from request, checking X-Forwarded-For first."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _build_401_response(detail: str) -> JSONResponse:
    """Build a standardized 401 JSON error response."""
    return JSONResponse(
        status_code=401,
        content={"detail": detail},
        headers={"WWW-Authenticate": "Bearer"},
    )


# ─────────────────────────────────────────────────────────────────────────────
# JWT Authentication Middleware
# ─────────────────────────────────────────────────────────────────────────────


class JWTAuthMiddleware(BaseHTTPMiddleware):
    """
    Starlette middleware enforcing JWT Bearer authentication.

    Public paths (/, /health, /ready, /docs, /openapi.json, /redoc)
    are excluded from authentication. All other paths — including
    /mcp/* — require a valid Authorization: Bearer <token> header.

    On successful authentication, decoded user info is attached to
    ``request.state.user`` as a dict with keys: sub, exp, iat.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        # Skip auth for public paths
        if _is_public_path(request.url.path):
            return await call_next(request)

        client_ip = _get_client_ip(request)

        # Extract Authorization header
        auth_header = request.headers.get("authorization")
        if not auth_header:
            logger.warning(
                "Auth failure: missing Authorization header | ip=%s path=%s",
                client_ip,
                request.url.path,
            )
            return _build_401_response("Missing Authorization header")

        # Validate Bearer scheme
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            logger.warning(
                "Auth failure: invalid Authorization scheme | ip=%s path=%s",
                client_ip,
                request.url.path,
            )
            return _build_401_response(
                "Invalid Authorization header format. Expected: Bearer <token>"
            )

        raw_token = parts[1]

        # Decode and verify JWT using shared decode_token()
        try:
            token_data = decode_token(raw_token)

            # Attach decoded user info to request state
            request.state.user = {
                "sub": token_data.subject,
                "scopes": token_data.scopes,
                "exp": token_data.expires_at.isoformat(),
                "iat": token_data.issued_at.isoformat(),
            }

        except (TokenExpiredError, InvalidTokenError) as exc:
            logger.warning(
                "Auth failure: %s | ip=%s path=%s",
                str(exc),
                client_ip,
                request.url.path,
            )
            return _build_401_response(str(exc))

        return await call_next(request)
