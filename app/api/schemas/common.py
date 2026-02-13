"""
Common response and error schemas shared across the API.
"""

from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class BaseResponse(BaseModel, Generic[T]):
    """Standard API response wrapper."""

    success: bool = Field(default=True, description="Whether the request succeeded")
    data: T | None = Field(default=None, description="Response data")
    message: str | None = Field(default=None, description="Optional message")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Response timestamp"
    )


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response for list endpoints."""

    items: list[T] = Field(default_factory=list, description="List of items")
    total: int = Field(default=0, description="Total number of items")
    page: int = Field(default=1, description="Current page number")
    page_size: int = Field(default=50, description="Items per page")
    has_next: bool = Field(default=False, description="Whether more pages exist")


class HealthStatus(BaseModel):
    """Health check response schema."""

    status: str = Field(description="Overall health status")
    database: str = Field(description="Database connection status")
    redis: str = Field(description="Redis connection status")
    read_only_mode: bool = Field(description="Whether read-only mode is enabled")
    version: str = Field(description="Application version")


class QueryResult(BaseModel):
    """SQL query result schema."""

    columns: list[str] = Field(description="Column names")
    rows: list[dict[str, Any]] = Field(description="Result rows")
    row_count: int = Field(description="Number of rows returned")
    execution_time_ms: float = Field(description="Query execution time in milliseconds")
    truncated: bool = Field(
        default=False, description="Whether results were truncated due to max_rows"
    )
