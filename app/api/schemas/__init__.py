"""API schemas package."""

from app.api.schemas.common import (
    BaseResponse,
    HealthStatus,
    PaginatedResponse,
    QueryResult,
)
from app.api.schemas.errors import ErrorCode, ErrorDetail, ErrorResponse
from app.api.schemas.mcp import (
    MCPError,
    MCPMethod,
    MCPPromptDefinition,
    MCPRequest,
    MCPResourceDefinition,
    MCPResponse,
    MCPToolCallRequest,
    MCPToolCallResult,
    MCPToolDefinition,
)

__all__ = [
    # Common
    "BaseResponse",
    "PaginatedResponse",
    "HealthStatus",
    "QueryResult",
    # Errors
    "ErrorCode",
    "ErrorDetail",
    "ErrorResponse",
    # MCP
    "MCPMethod",
    "MCPRequest",
    "MCPResponse",
    "MCPError",
    "MCPToolDefinition",
    "MCPToolCallRequest",
    "MCPToolCallResult",
    "MCPResourceDefinition",
    "MCPPromptDefinition",
]
