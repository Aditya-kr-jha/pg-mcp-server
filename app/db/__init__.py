"""
Database layer package.

Provides PostgreSQL connection pooling, schema introspection, and safe query execution.
"""

from app.db.connection import DatabasePool
from app.db.enums import ConnectionStatus, QueryType
from app.db.executor import (
    QueryExecutionError,
    QueryExecutor,
    QueryResult,
    QueryValidationError,
    detect_query_type,
)
from app.db.introspection import (
    get_all_schemas,
    get_columns,
    get_foreign_keys,
    get_full_schema_info,
    get_indexes,
    get_primary_keys,
    get_schema_description,
    get_table_row_count,
    get_tables,
)

__all__ = [
    # Connection
    "DatabasePool",
    # Enums
    "ConnectionStatus",
    "QueryType",
    # Executor
    "QueryExecutor",
    "QueryResult",
    "QueryValidationError",
    "QueryExecutionError",
    "detect_query_type",
    # Introspection
    "get_all_schemas",
    "get_schema_description",
    "get_tables",
    "get_columns",
    "get_primary_keys",
    "get_foreign_keys",
    "get_indexes",
    "get_table_row_count",
    "get_full_schema_info",
]
