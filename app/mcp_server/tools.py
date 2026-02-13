"""
MCP Tool handlers for database operations.
"""

import json
import logging
from typing import Any

from mcp.types import TextContent, Tool

from app.db import QueryExecutor, QueryValidationError, get_all_schemas
from app.db.executor import QueryExecutionError
from app.intelligence.text2sql import nl_to_sql

logger = logging.getLogger(__name__)


def get_tool_definitions() -> list[Tool]:
    """
    Get all available MCP tool definitions.

    Returns:
        List of Tool objects defining available database operations.
    """
    return [
        Tool(
            name="list_tables",
            description=(
                "List all tables in the database with their schemas and column information. "
                "Use this FIRST to understand the database structure before running queries."
            ),
            inputSchema={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        Tool(
            name="run_sql_query",
            description=(
                "Execute a read-only SQL query against the PostgreSQL database. "
                "Only SELECT statements are allowed. Always include a LIMIT clause "
                "to avoid returning too many rows. Results are capped at 1000 rows."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "The SQL SELECT query to execute",
                    },
                },
                "required": ["sql"],
            },
        ),
        Tool(
            name="ask_database",
            description=(
                "Ask a natural language question about the database. "
                "The system will automatically convert your question to SQL and execute it. "
                "Example: 'How many customers signed up last month?'"
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "Natural language question about the database",
                    },
                },
                "required": ["question"],
            },
        ),
    ]


async def handle_tool_call(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """
    Handle an MCP tool call by routing to the appropriate handler.

    Args:
        name: Name of the tool to call
        arguments: Tool input arguments

    Returns:
        List of TextContent with the tool result

    Raises:
        ValueError: If tool name is unknown
    """
    logger.info("Handling tool call: %s with arguments: %s", name, arguments)

    if name == "list_tables":
        return await _handle_list_tables()

    elif name == "run_sql_query":
        sql = arguments.get("sql", "")
        return await _handle_run_sql_query(sql)

    elif name == "ask_database":
        question = arguments.get("question", "")
        return await _handle_ask_database(question)

    else:
        raise ValueError(f"Unknown tool: {name}")


async def _handle_list_tables() -> list[TextContent]:
    """
    Handle list_tables tool call.

    Returns schema structure as JSON.
    """
    schemas = await get_all_schemas()

    result = json.dumps(schemas, indent=2, default=str)

    logger.info("list_tables: returned %d schemas", len(schemas))

    return [TextContent(type="text", text=result)]


async def _handle_run_sql_query(sql: str) -> list[TextContent]:
    """
    Handle run_sql_query tool call.

    Executes the SQL query and returns formatted results.
    """
    try:
        query_result = await QueryExecutor.execute(sql)

        result = {
            "sql": sql,
            "columns": query_result.columns,
            "rows": query_result.rows,
            "row_count": query_result.row_count,
            "execution_time_ms": round(query_result.execution_time_ms, 2),
            "truncated": query_result.truncated,
        }

        logger.info(
            "run_sql_query: returned %d rows in %.2fms",
            query_result.row_count,
            query_result.execution_time_ms,
        )

        return [TextContent(type="text", text=json.dumps(result, indent=2, default=str))]

    except QueryValidationError as e:
        logger.warning("run_sql_query validation error: %s", e.message)
        return [TextContent(type="text", text=f"Query validation error: {e.message}")]

    except Exception as e:
        logger.error("run_sql_query execution error: %s", str(e))
        return [TextContent(type="text", text=f"Query execution error: {str(e)}")]


async def _handle_ask_database(question: str) -> list[TextContent]:
    """
    Handle ask_database tool call.

    Converts a natural-language question to SQL via LangChain,
    executes the generated query, and returns both the SQL and results.
    """
    if not question or not question.strip():
        return [
            TextContent(
                type="text",
                text="Error: Please provide a non-empty question.",
            )
        ]

    logger.info("ask_database called with question: %s", question)

    try:
        # 1. Convert question → SQL
        generated_sql = await nl_to_sql(question)

        # 2. Execute the generated SQL
        query_result = await QueryExecutor.execute(generated_sql)

        # 3. Build the response with both SQL and results
        result_data = {
            "columns": query_result.columns,
            "rows": query_result.rows,
            "row_count": query_result.row_count,
            "execution_time_ms": round(query_result.execution_time_ms, 2),
            "truncated": query_result.truncated,
        }

        response_text = (
            f"**Generated SQL:**\n"
            f"```sql\n{generated_sql}\n```\n\n"
            f"**Results ({query_result.row_count} rows):**\n"
            f"```json\n{json.dumps(result_data, indent=2, default=str)}\n```"
        )

        logger.info(
            "ask_database: generated SQL returned %d rows in %.2fms",
            query_result.row_count,
            query_result.execution_time_ms,
        )

        return [TextContent(type="text", text=response_text)]

    except ValueError as e:
        # NL-to-SQL conversion or validation failed
        logger.warning("ask_database NL-to-SQL error: %s", str(e))
        return [
            TextContent(
                type="text",
                text=(
                    f"I couldn't generate a valid SQL query for your question.\n\n"
                    f"**Error:** {e}\n\n"
                    f"**Tip:** Try rephrasing your question, or use the "
                    f"'list_tables' tool first to see available tables, then "
                    f"use 'run_sql_query' with your own SQL."
                ),
            )
        ]

    except QueryValidationError as e:
        logger.warning("ask_database generated unsafe SQL: %s", e.message)
        return [
            TextContent(
                type="text",
                text=(
                    f"The generated SQL was rejected by safety validation.\n\n"
                    f"**Reason:** {e.message}\n\n"
                    f"Please rephrase your question or use 'run_sql_query' directly."
                ),
            )
        ]

    except QueryExecutionError as e:
        logger.error("ask_database query execution failed: %s", e.message)
        return [
            TextContent(
                type="text",
                text=(
                    f"The generated SQL failed to execute.\n\n"
                    f"**Error:** {e.message}\n\n"
                    f"Try rephrasing your question or check the database schema "
                    f"with 'list_tables'."
                ),
            )
        ]

    except Exception as e:
        logger.error("ask_database unexpected error: %s", str(e), exc_info=True)
        return [
            TextContent(
                type="text",
                text=f"An unexpected error occurred: {str(e)}",
            )
        ]
