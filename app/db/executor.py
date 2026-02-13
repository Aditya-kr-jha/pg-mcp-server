"""
Safe SQL execution layer with read-only enforcement and validation.
"""

import re
import time
from typing import Any

import logging
from pydantic import BaseModel, Field

from app.cache.redis_cache import RedisCache
from app.config import settings
from app.db.connection import DatabasePool
from app.db.enums import QueryType

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Write operation patterns for validation
# ─────────────────────────────────────────────────────────────────────────────

WRITE_PATTERNS = [
    r"\bINSERT\b",
    r"\bUPDATE\b",
    r"\bDELETE\b",
    r"\bDROP\b",
    r"\bCREATE\b",
    r"\bALTER\b",
    r"\bTRUNCATE\b",
    r"\bGRANT\b",
    r"\bREVOKE\b",
    r"\bEXEC\b",
    r"\bEXECUTE\b",
    r"\bCOPY\b",
    r"\bCOMMIT\b",
    r"\bROLLBACK\b",
    r"\bSAVEPOINT\b",
    r"\bLOCK\b",
    r"\bUNLOCK\b",
    r"\bVACUUM\b",
    r"\bANALYZE\b",
    r"\bREINDEX\b",
    r"\bCLUSTER\b",
    r"\bREFRESH\b",
    r"\bSET\s+SESSION\b",
    r"\bSET\s+LOCAL\b",
]

WRITE_REGEX = re.compile("|".join(WRITE_PATTERNS), re.IGNORECASE)

# Pattern to detect multiple statements
MULTI_STATEMENT_REGEX = re.compile(r";\s*\S")


# ─────────────────────────────────────────────────────────────────────────────
# Exceptions
# ─────────────────────────────────────────────────────────────────────────────


class QueryValidationError(Exception):
    """Raised when query validation fails."""

    def __init__(self, message: str, query: str | None = None) -> None:
        self.message = message
        self.query = query
        super().__init__(message)


class QueryExecutionError(Exception):
    """Raised when query execution fails."""

    def __init__(self, message: str, query: str | None = None) -> None:
        self.message = message
        self.query = query
        super().__init__(message)


# ─────────────────────────────────────────────────────────────────────────────
# Result Model
# ─────────────────────────────────────────────────────────────────────────────


class QueryResult(BaseModel):
    """Result of a query execution."""

    columns: list[str] = Field(description="Column names")
    rows: list[dict[str, Any]] = Field(description="Result rows")
    row_count: int = Field(description="Number of rows returned")
    truncated: bool = Field(default=False, description="Whether results were truncated")
    execution_time_ms: float = Field(description="Execution time in milliseconds")


# ─────────────────────────────────────────────────────────────────────────────
# QueryExecutor Class
# ─────────────────────────────────────────────────────────────────────────────


class QueryExecutor:
    """
    Safe query executor with validation and read-only enforcement.
    
    All methods are static - no instantiation required.
    
    Usage:
        QueryExecutor.validate(sql)  # Raises QueryValidationError if invalid
        result = await QueryExecutor.execute(sql)
    """

    @staticmethod
    def validate(sql: str) -> None:
        """
        Validate a SQL query for safety.
        
        Raises QueryValidationError if:
        - Query is empty
        - Query contains write keywords when read_only mode is on
        - Query contains multiple statements (semicolons followed by non-whitespace)
        
        Args:
            sql: SQL query string
            
        Raises:
            QueryValidationError: If validation fails
        """
        # Check for empty query
        if not sql or not sql.strip():
            raise QueryValidationError("Query is empty", sql)

        # Check for multiple statements
        if MULTI_STATEMENT_REGEX.search(sql):
            raise QueryValidationError(
                "Multiple SQL statements are not allowed", sql
            )

        # Check for write operations in read-only mode
        if settings.read_only:
            match = WRITE_REGEX.search(sql)
            if match:
                raise QueryValidationError(
                    f"Write operation '{match.group()}' not allowed in read-only mode",
                    sql,
                )

    @staticmethod
    async def execute(
        sql: str,
        params: list[Any] | None = None,
    ) -> QueryResult:
        """
        Execute a SQL query safely with all validations.
        
        Args:
            sql: SQL query string
            params: Query parameters for parameterized queries
            
        Returns:
            QueryResult with columns, rows, and metadata
            
        Raises:
            QueryValidationError: If query validation fails
            QueryExecutionError: If query execution fails
        """
        # Validate first
        QueryExecutor.validate(sql)

        # Check cache before executing
        cached = await RedisCache.get_query_result(sql)
        if cached is not None:
            logger.info("Returning cached query result")
            return QueryResult(**cached)

        logger.info(
            "Executing query: %s",
            sql[:100] + "..." if len(sql) > 100 else sql,
        )

        start_time = time.perf_counter()

        try:
            pool = DatabasePool.get_pool()
            async with pool.acquire() as conn:
                # Set statement timeout
                await conn.execute(
                    f"SET statement_timeout = {settings.pg_statement_timeout_ms}"
                )

                # Execute query
                if params:
                    rows = await conn.fetch(sql, *params)
                else:
                    rows = await conn.fetch(sql)

                execution_time_ms = (time.perf_counter() - start_time) * 1000

                # Check if we need to truncate
                truncated = len(rows) > settings.max_rows
                if truncated:
                    rows = rows[: settings.max_rows]

                # Extract column names
                columns = list(rows[0].keys()) if rows else []

                # Convert to list of dicts
                result_rows = [dict(row) for row in rows]

                logger.info(
                    "Query executed: row_count=%d, execution_time_ms=%.2f, truncated=%s",
                    len(result_rows),
                    execution_time_ms,
                    truncated,
                )

                query_result = QueryResult(
                    columns=columns,
                    rows=result_rows,
                    row_count=len(result_rows),
                    execution_time_ms=execution_time_ms,
                    truncated=truncated,
                )

                # Cache the result
                await RedisCache.set_query_result(
                    sql, query_result.model_dump(),
                )

                return query_result

        except QueryValidationError:
            raise
        except Exception as e:
            execution_time_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "Query failed: error=%s, execution_time_ms=%.2f",
                str(e),
                execution_time_ms,
            )
            raise QueryExecutionError(str(e), sql) from e

    @staticmethod
    async def explain(sql: str) -> dict[str, Any]:
        """
        Get query execution plan using EXPLAIN ANALYZE.
        
        Args:
            sql: SQL query string
            
        Returns:
            Dictionary with execution plan details
        """
        QueryExecutor.validate(sql)

        explain_sql = f"EXPLAIN (ANALYZE, COSTS, VERBOSE, BUFFERS, FORMAT JSON) {sql}"

        pool = DatabasePool.get_pool()
        async with pool.acquire() as conn:
            result = await conn.fetchval(explain_sql)

        return {"plan": result}


# ─────────────────────────────────────────────────────────────────────────────
# Helper Functions
# ─────────────────────────────────────────────────────────────────────────────


def detect_query_type(sql: str) -> QueryType:
    """
    Detect the type of SQL query.

    Args:
        sql: SQL query string

    Returns:
        QueryType enum value
    """
    sql_upper = sql.strip().upper()

    if sql_upper.startswith("SELECT"):
        return QueryType.SELECT
    elif sql_upper.startswith("EXPLAIN"):
        return QueryType.EXPLAIN
    elif sql_upper.startswith("WITH"):
        if "SELECT" in sql_upper:
            return QueryType.SELECT
        return QueryType.UNKNOWN
    elif any(pattern in sql_upper for pattern in ["INSERT", "UPDATE", "DELETE"]):
        return QueryType.WRITE
    elif any(pattern in sql_upper for pattern in ["CREATE", "ALTER", "DROP"]):
        return QueryType.DDL
    else:
        return QueryType.UNKNOWN
