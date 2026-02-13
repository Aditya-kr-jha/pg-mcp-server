"""
Database-related enumerations.
"""

from enum import Enum


class QueryType(str, Enum):
    """Types of SQL queries."""

    SELECT = "select"
    EXPLAIN = "explain"
    WRITE = "write"
    DDL = "ddl"
    UNKNOWN = "unknown"


class ConnectionStatus(str, Enum):
    """Database connection status."""

    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"
    INITIALIZING = "initializing"
