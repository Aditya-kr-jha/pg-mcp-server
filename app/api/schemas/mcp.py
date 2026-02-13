"""
MCP (Model Context Protocol) request and response schemas.
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class MCPMethod(str, Enum):
    """Supported MCP methods."""

    INITIALIZE = "initialize"
    LIST_TOOLS = "tools/list"
    CALL_TOOL = "tools/call"
    LIST_RESOURCES = "resources/list"
    READ_RESOURCE = "resources/read"
    LIST_PROMPTS = "prompts/list"
    GET_PROMPT = "prompts/get"


class MCPRequest(BaseModel):
    """Base MCP JSON-RPC request."""

    jsonrpc: str = Field(default="2.0", description="JSON-RPC version")
    id: str | int = Field(description="Request ID")
    method: str = Field(description="MCP method name")
    params: dict[str, Any] | None = Field(default=None, description="Method parameters")


class MCPResponse(BaseModel):
    """Base MCP JSON-RPC response."""

    jsonrpc: str = Field(default="2.0", description="JSON-RPC version")
    id: str | int = Field(description="Request ID")
    result: dict[str, Any] | None = Field(default=None, description="Method result")
    error: dict[str, Any] | None = Field(default=None, description="Error object")


class MCPError(BaseModel):
    """MCP error object."""

    code: int = Field(description="Error code")
    message: str = Field(description="Error message")
    data: dict[str, Any] | None = Field(default=None, description="Additional error data")


class MCPToolDefinition(BaseModel):
    """MCP tool definition for tools/list response."""

    name: str = Field(description="Tool name")
    description: str = Field(description="Tool description")
    inputSchema: dict[str, Any] = Field(description="JSON Schema for tool input")


class MCPToolCallRequest(BaseModel):
    """MCP tool call request parameters."""

    name: str = Field(description="Tool name to invoke")
    arguments: dict[str, Any] = Field(default_factory=dict, description="Tool arguments")


class MCPToolCallResult(BaseModel):
    """MCP tool call result."""

    content: list[dict[str, Any]] = Field(description="Result content blocks")
    isError: bool = Field(default=False, description="Whether result is an error")


class MCPResourceDefinition(BaseModel):
    """MCP resource definition for resources/list response."""

    uri: str = Field(description="Resource URI")
    name: str = Field(description="Resource name")
    description: str | None = Field(default=None, description="Resource description")
    mimeType: str | None = Field(default=None, description="Resource MIME type")


class MCPPromptDefinition(BaseModel):
    """MCP prompt definition for prompts/list response."""

    name: str = Field(description="Prompt name")
    description: str | None = Field(default=None, description="Prompt description")
    arguments: list[dict[str, Any]] | None = Field(
        default=None, description="Prompt arguments"
    )
