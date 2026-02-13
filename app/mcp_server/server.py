"""
MCP Server wiring for pg-mcp-server.

Creates the MCP server instance and registers all handlers using decorators.
"""

import logging

from mcp.server import Server
from mcp.types import Resource, TextContent, Tool
from pydantic import AnyUrl

from app.mcp_server.resources import list_all_resources, read_resource
from app.mcp_server.tools import get_tool_definitions, handle_tool_call

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# MCP Server Instance
# ─────────────────────────────────────────────────────────────────────────────

mcp_server = Server("pg-mcp-server")


# ─────────────────────────────────────────────────────────────────────────────
# Resource Handlers
# ─────────────────────────────────────────────────────────────────────────────


@mcp_server.list_resources()
async def handle_list_resources() -> list[Resource]:
    """
    MCP handler for listing all available resources.
    
    Exposes all database tables as browsable resources.
    """
    logger.debug("MCP list_resources called")
    return await list_all_resources()


@mcp_server.read_resource()
async def handle_read_resource(uri: AnyUrl) -> str:
    """
    MCP handler for reading a specific resource.
    
    Returns full column details for the requested table.
    """
    logger.debug("MCP read_resource called: %s", uri)
    return await read_resource(str(uri))


# ─────────────────────────────────────────────────────────────────────────────
# Tool Handlers
# ─────────────────────────────────────────────────────────────────────────────


@mcp_server.list_tools()
async def handle_list_tools() -> list[Tool]:
    """
    MCP handler for listing all available tools.
    
    Returns tool definitions for list_tables, run_sql_query, ask_database.
    """
    logger.debug("MCP list_tools called")
    return get_tool_definitions()


@mcp_server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    """
    MCP handler for calling a tool.
    
    Routes to appropriate handler based on tool name.
    """
    logger.debug("MCP call_tool called: %s with %s", name, arguments)
    return await handle_tool_call(name, arguments or {})
