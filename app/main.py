"""
FastAPI entry point for PG-MCP Server.

Exposes:
  - REST endpoints: /, /health, /ready
  - Admin endpoints: POST /admin/token
  - MCP protocol via Streamable HTTP at /mcp/

Middleware stack (outermost → innermost):
  1. CORSMiddleware
  2. RequestLoggingMiddleware
  3. JWTAuthMiddleware
"""

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from datetime import datetime, timezone

import logging

from fastapi import FastAPI, HTTPException
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.routing import Mount

from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from app.api.routes.admin import router as admin_router
from app.auth.middleware import JWTAuthMiddleware
from app.cache.redis_cache import RedisCache
from app.config import settings
from app.db import DatabasePool
from app.logging.middleware import RequestLoggingMiddleware
from app.mcp_server.server import mcp_server
from app.schemas import HealthResponse, ReadinessResponse, RootInfoResponse

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# MCP Session Manager
# ─────────────────────────────────────────────────────────────────────────────

session_manager = StreamableHTTPSessionManager(
    app=mcp_server,
    json_response=False,
    stateless=False,
)


# ─────────────────────────────────────────────────────────────────────────────
# Lifespan
# ─────────────────────────────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """
    Lifespan context manager for database pool, Redis, and MCP session manager.

    Startup order:
      1. PostgreSQL connection pool
      2. Redis cache (optional — warns on failure, does not crash)
      3. MCP StreamableHTTP session manager

    Shutdown is handled automatically by context manager unwinding.
    """
    logger.info("🐘 PG-MCP Server: Starting up...")

    # 1. Initialize PostgreSQL connection pool
    try:
        await DatabasePool.initialize()
        logger.info("✅ PostgreSQL connection pool initialized")
    except Exception as exc:
        logger.error("❌ Failed to initialize PostgreSQL: %s", exc)
        raise

    # 2. Initialize Redis (optional — never crash)
    try:
        await RedisCache.get_client()
        logger.info("✅ Redis cache connected")
    except Exception as exc:
        logger.warning(
            "⚠️  Redis unavailable — caching disabled: %s", exc
        )

    # 3. Start MCP session manager (manages transport lifecycle)
    async with session_manager.run():
        logger.info("✅ MCP Streamable HTTP session manager started")
        logger.info("🚀 PG-MCP Server: Ready to accept connections")

        yield

    # Shutdown (context managers unwind in reverse)
    logger.info("🔌 PG-MCP Server: Shutting down...")
    await RedisCache.close()
    await DatabasePool.close()
    logger.info("🌙 PG-MCP Server: Shutdown complete")


# ─────────────────────────────────────────────────────────────────────────────
# MCP Starlette Sub-Application
# ─────────────────────────────────────────────────────────────────────────────

mcp_app = Starlette(
    routes=[
        Mount("/", app=session_manager.handle_request),
    ],
)

# ─────────────────────────────────────────────────────────────────────────────
# FastAPI Application
# ─────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    lifespan=lifespan,
    title="PG-MCP Server",
    description=(
        "A Model Context Protocol (MCP) server that exposes PostgreSQL safely to LLMs. "
        "Provides schema introspection, analytics queries, explain plans, "
        "and read-only business insights."
    ),
    version="0.1.0",
)

# ── Middleware (outermost first, innermost executed first) ────────────────────

# CORS — required for browser-based MCP clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to specific domains in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request logging — captures all requests with structured context
app.add_middleware(RequestLoggingMiddleware)

# JWT authentication — protects non-public endpoints
app.add_middleware(JWTAuthMiddleware)

# ── Routers ──────────────────────────────────────────────────────────────────

app.include_router(admin_router)

# Mount MCP transport at /mcp/
app.mount("/mcp", mcp_app)


# ─────────────────────────────────────────────────────────────────────────────
# REST Endpoints
# ─────────────────────────────────────────────────────────────────────────────


@app.get("/", response_model=RootInfoResponse)
async def root() -> RootInfoResponse:
    """Root endpoint — verify the PG-MCP server is online."""
    return RootInfoResponse(
        system="PG-MCP Server",
        status="Online",
        mode="Read-Only" if settings.read_only else "Read-Write",
        docs_url="/docs",
        mcp_endpoint="/mcp/",
        capabilities=[
            "schema_introspection",
            "analytics_queries",
            "explain_plans",
            "business_insights",
        ],
        message="Safe PostgreSQL access for LLMs.",
    )


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint for monitoring tools (Docker, K8s).

    Reports database and Redis connectivity plus server configuration.
    """
    db_healthy = await DatabasePool.check_health()

    # Determine Redis status
    redis_status = "unavailable"
    if RedisCache.is_connected():
        try:
            client = await RedisCache.get_client()
            await client.ping()
            redis_status = "connected"
        except Exception:
            redis_status = "unavailable"

    return HealthResponse(
        status="healthy" if db_healthy else "degraded",
        database="connected" if db_healthy else "disconnected",
        redis=redis_status,
        read_only_mode=settings.read_only,
        version="0.1.0",
    )


@app.get("/ready")
async def readiness_check() -> ReadinessResponse:
    """Readiness probe — checks if the service is ready to accept traffic."""
    db_healthy = await DatabasePool.check_health()

    if not db_healthy:
        raise HTTPException(status_code=503, detail="Database not ready")

    return ReadinessResponse(
        ready=True,
        timestamp=datetime.now(tz=timezone.utc),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
        log_level=settings.log_level,
    )
