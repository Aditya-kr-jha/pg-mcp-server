"""
Pydantic v2 response schemas for FastAPI endpoints.

Provides typed, validated response models for health, readiness,
and root information endpoints.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response schema for the /health endpoint."""

    status: Literal["healthy", "degraded"] = Field(
        description="Overall system health status"
    )
    database: Literal["connected", "disconnected"] = Field(
        description="PostgreSQL connection status"
    )
    redis: Literal["connected", "disconnected", "unavailable"] = Field(
        description="Redis connection status"
    )
    read_only_mode: bool = Field(
        description="Whether the server is in read-only mode"
    )
    version: str = Field(description="Server version string")


class ReadinessResponse(BaseModel):
    """Response schema for the /ready endpoint."""

    ready: bool = Field(description="Whether the service is ready to accept traffic")
    timestamp: datetime = Field(description="Timestamp of the readiness check")


class RootInfoResponse(BaseModel):
    """Response schema for the / root endpoint."""

    system: str = Field(description="System name")
    status: str = Field(description="Current server status")
    mode: str = Field(description="Current operation mode")
    docs_url: str = Field(description="URL path to API documentation")
    mcp_endpoint: str = Field(description="URL path to the MCP transport endpoint")
    capabilities: list[str] = Field(description="List of supported capabilities")
    message: str = Field(description="Human-readable server description")
