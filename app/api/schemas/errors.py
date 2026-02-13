"""
Error response schemas for standardized error handling.
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ErrorCode(str, Enum):
    """Application error codes."""

    # General errors
    INTERNAL_ERROR = "INTERNAL_ERROR"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"

    # Database errors
    DATABASE_ERROR = "DATABASE_ERROR"
    CONNECTION_ERROR = "CONNECTION_ERROR"
    QUERY_TIMEOUT = "QUERY_TIMEOUT"
    QUERY_FORBIDDEN = "QUERY_FORBIDDEN"
    SCHEMA_NOT_ALLOWED = "SCHEMA_NOT_ALLOWED"

    # MCP errors
    MCP_INVALID_REQUEST = "MCP_INVALID_REQUEST"
    MCP_METHOD_NOT_FOUND = "MCP_METHOD_NOT_FOUND"
    MCP_TOOL_NOT_FOUND = "MCP_TOOL_NOT_FOUND"

    # Rate limiting
    RATE_LIMITED = "RATE_LIMITED"


class ErrorDetail(BaseModel):
    """Detailed error information."""

    field: str | None = Field(default=None, description="Field that caused the error")
    message: str = Field(description="Error message")
    value: Any | None = Field(default=None, description="Invalid value")


class ErrorResponse(BaseModel):
    """Standard error response schema."""

    success: bool = Field(default=False, description="Always false for errors")
    error_code: ErrorCode = Field(description="Application error code")
    message: str = Field(description="Human-readable error message")
    details: list[ErrorDetail] | None = Field(
        default=None, description="Additional error details"
    )
    request_id: str | None = Field(
        default=None, description="Request ID for tracing"
    )


class MCPErrorResponse(BaseModel):
    """MCP-specific error response following JSON-RPC spec."""

    jsonrpc: str = Field(default="2.0", description="JSON-RPC version")
    id: str | int | None = Field(default=None, description="Request ID")
    error: dict[str, Any] = Field(description="Error object")


# MCP standard error codes (from JSON-RPC 2.0 spec)
MCP_PARSE_ERROR = -32700
MCP_INVALID_REQUEST = -32600
MCP_METHOD_NOT_FOUND = -32601
MCP_INVALID_PARAMS = -32602
MCP_INTERNAL_ERROR = -32603
