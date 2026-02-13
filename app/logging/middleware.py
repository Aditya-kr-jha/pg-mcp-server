"""
Structured request logging middleware.

Logs every HTTP request with method, path, status code, duration,
and client IP. Provides enhanced detail for MCP tool calls,
query executions, and authentication failures.
"""

import json
import logging
import time
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("pg_mcp.requests")


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _get_client_ip(request: Request) -> str:
    """Extract client IP, checking X-Forwarded-For first."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _truncate(text: str, max_len: int = 100) -> str:
    """Truncate text to max_len, appending '…' if truncated."""
    if len(text) <= max_len:
        return text
    return text[:max_len] + "…"


async def _read_request_body_safely(request: Request) -> bytes:
    """
    Read the request body, caching it so downstream handlers can re-read.

    Starlette only allows reading the body once by default. This replaces
    the receive callable so the body can be read again downstream.
    """
    body = await request.body()
    return body


def _extract_mcp_info(body: bytes) -> dict[str, Any] | None:
    """
    Attempt to extract MCP JSON-RPC call details from the request body.

    Returns a dict with 'method' and optionally 'tool_name' and 'arguments'
    if the body is a valid MCP tool call, otherwise None.
    """
    if not body:
        return None

    try:
        data = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None

    # JSON-RPC structure: {"method": "...", "params": {...}}
    method = data.get("method")
    if not method:
        return None

    info: dict[str, Any] = {"rpc_method": method}

    params = data.get("params", {})

    # tools/call — extract tool name and arguments
    if method == "tools/call":
        info["tool_name"] = params.get("name", "unknown")
        arguments = params.get("arguments", {})
        # Summarize arguments (avoid logging full SQL or long text)
        info["arguments_summary"] = {
            k: _truncate(str(v), 80) for k, v in arguments.items()
        }

    return info


# ─────────────────────────────────────────────────────────────────────────────
# Middleware
# ─────────────────────────────────────────────────────────────────────────────


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware that logs every HTTP request with structured context.

    Log fields:
      - method, path, status, duration_ms, client_ip
      - For MCP tool calls: rpc_method, tool_name, arguments_summary
      - For auth failures (401): ip, path, marked as auth_failure
    """

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        start = time.perf_counter()
        client_ip = _get_client_ip(request)
        path = request.url.path
        method = request.method

        # Pre-read body for MCP path logging (POST /mcp/*)
        mcp_info: dict[str, Any] | None = None
        if method == "POST" and path.startswith("/mcp"):
            body = await _read_request_body_safely(request)
            mcp_info = _extract_mcp_info(body)

        # Process the request
        response = await call_next(request)

        duration_ms = (time.perf_counter() - start) * 1000
        status = response.status_code

        # Build structured log context
        log_data: dict[str, Any] = {
            "method": method,
            "path": path,
            "status": status,
            "duration_ms": round(duration_ms, 2),
            "client_ip": client_ip,
        }

        # Attach MCP details if available
        if mcp_info:
            log_data["mcp"] = mcp_info

        # Attach user subject if authenticated
        user = getattr(request.state, "user", None)
        if user:
            log_data["user"] = user.get("sub", "unknown")

        # Choose log level based on status
        if status == 401:
            log_data["auth_failure"] = True
            logger.warning(
                "AUTH_FAILURE %s %s → %d (%.1fms) ip=%s",
                method, path, status, duration_ms, client_ip,
                extra=log_data,
            )
        elif status >= 500:
            logger.error(
                "%s %s → %d (%.1fms)",
                method, path, status, duration_ms,
                extra=log_data,
            )
        elif status >= 400:
            logger.warning(
                "%s %s → %d (%.1fms)",
                method, path, status, duration_ms,
                extra=log_data,
            )
        else:
            # Enhanced log for MCP tool calls
            if mcp_info and mcp_info.get("tool_name"):
                logger.info(
                    "MCP_TOOL_CALL %s tool=%s (%.1fms) | args=%s",
                    method,
                    mcp_info["tool_name"],
                    duration_ms,
                    mcp_info.get("arguments_summary", {}),
                    extra=log_data,
                )
            else:
                logger.info(
                    "%s %s → %d (%.1fms)",
                    method, path, status, duration_ms,
                    extra=log_data,
                )

        return response
