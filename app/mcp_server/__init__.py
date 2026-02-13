"""
MCP Server module for pg-mcp-server.

Exposes PostgreSQL as browsable resources and executable tools
via the Model Context Protocol (MCP).
"""

from app.mcp_server.resources import list_all_resources, read_resource
from app.mcp_server.tools import get_tool_definitions, handle_tool_call
from app.mcp_server.server import mcp_server

__all__ = [
    # Server
    "mcp_server",
    # Resources
    "list_all_resources",
    "read_resource",
    # Tools
    "get_tool_definitions",
    "handle_tool_call",
]
