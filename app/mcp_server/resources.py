"""
MCP Resource handlers for exposing PostgreSQL tables as browsable resources.
"""

import json
import logging
from typing import Any

from mcp.types import Resource

from app.db import get_all_schemas
from app.db.introspection import get_columns

logger = logging.getLogger(__name__)


async def list_all_resources() -> list[Resource]:
    """
    List all database tables as MCP resources.
    
    Queries PostgreSQL via get_all_schemas() and converts each table
    into an MCP Resource object.
    
    Returns:
        List of Resource objects, one per database table:
        - uri: "postgres://{schema}/{table_name}"
        - name: "{schema}.{table_name}"
        - description: "PostgreSQL table with columns: col1 (type), ..."
        - mimeType: "application/json"
    """
    schemas = await get_all_schemas()
    resources: list[Resource] = []

    for schema_info in schemas:
        schema_name = schema_info["schema"]
        
        for table in schema_info["tables"]:
            table_name = table["name"]
            columns = table["columns"]
            
            # Build column description string
            column_desc = ", ".join(
                f"{col['name']} ({col['type']})" for col in columns[:5]
            )
            if len(columns) > 5:
                column_desc += f", ... (+{len(columns) - 5} more)"
            
            resource = Resource(
                uri=f"postgres://{schema_name}/{table_name}",
                name=f"{schema_name}.{table_name}",
                description=f"PostgreSQL table with columns: {column_desc}",
                mimeType="application/json",
            )
            resources.append(resource)

    logger.info("Listed %d database resources", len(resources))
    return resources


async def read_resource(uri: str) -> str:
    """
    Read a specific database table resource by URI.
    
    Queries only the specific table's columns instead of fetching
    the entire schema tree — much more efficient.
    
    Args:
        uri: Resource URI in format "postgres://{schema}/{table_name}"
        
    Returns:
        JSON string with full table column details
        
    Raises:
        ValueError: If URI format is invalid or table not found
    """
    # Parse URI: postgres://schema/table
    if not uri.startswith("postgres://"):
        raise ValueError(f"Invalid resource URI format: {uri}")
    
    path = uri[len("postgres://"):]
    parts = path.split("/")
    
    if len(parts) != 2:
        raise ValueError(f"Invalid resource URI format: {uri}. Expected postgres://schema/table")
    
    schema_name, table_name = parts
    
    # Query only the specific table's columns (single query, not the whole schema tree)
    columns = await get_columns(table_name, schema_name)
    
    if not columns:
        raise ValueError(f"Table not found: {schema_name}.{table_name}")
    
    logger.info("Read resource: %s.%s", schema_name, table_name)
    return json.dumps({
        "schema": schema_name,
        "table": table_name,
        "columns": columns,
    }, indent=2)
