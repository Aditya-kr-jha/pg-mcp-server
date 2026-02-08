from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

# TODO: Import your API routers here
# from app.api.schema_routes import router as schema_router
# from app.api.analytics_routes import router as analytics_router
# from app.api.explain_routes import router as explain_router
# from app.api.insights_routes import router as insights_router

# TODO: Import your database session manager
# from app.db.session import get_db_pool, close_db_pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for database connection pool
    and resource management.
    """
    # Startup: Initialize the PostgreSQL connection pool
    print("🐘 PG-MCP Server: Initializing PostgreSQL Connection Pool...")

    # TODO: Initialize your async connection pool here
    # app.state.db_pool = await get_db_pool()

    yield

    # Shutdown: Close database connections
    print("🔌 PG-MCP Server: Closing database connections...")

    # TODO: Close the connection pool
    # await close_db_pool(app.state.db_pool)

    print("🌙 PG-MCP Server: Shutdown complete.")


app = FastAPI(
    lifespan=lifespan,
    title="PG-MCP Server",
    description=(
        "A Model Context Protocol (MCP) server that exposes PostgreSQL safely to LLMs. "
        "Provides schema introspection, analytics queries, explain plans, and read-only business insights. "
        "Think: ChatGPT, but it can talk to a real production DB without being dangerous."
    ),
    version="0.1.0",
)

# CORS Configuration - Allow access from LLM clients and tools
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to specific domains in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    """
    Root endpoint to verify the PG-MCP server is online.
    """
    return {
        "system": "PG-MCP Server",
        "status": "Online",
        "mode": "Read-Only",
        "docs_url": "/docs",
        "capabilities": [
            "schema_introspection",
            "analytics_queries",
            "explain_plans",
            "business_insights",
        ],
        "message": "Safe PostgreSQL access for LLMs.",
    }


@app.get("/health")
def health_check():
    """
    Health check endpoint for monitoring tools (e.g., Docker, K8s).
    """
    return {
        "status": "healthy",
        "database": "connected",  # TODO: Add actual DB connection check
        "read_only_mode": True,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info",
    )
