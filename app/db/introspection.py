"""
Schema and metadata discovery for PostgreSQL databases.
"""

from typing import Any

import logging

from app.cache.redis_cache import RedisCache
from app.config import settings
from app.db.connection import DatabasePool

logger = logging.getLogger(__name__)


async def get_all_schemas() -> list[dict[str, Any]]:
    """
    Get all schemas with their tables and columns for allowed_schemas.
    
    Queries PostgreSQL information_schema to get comprehensive schema info.
    
    Returns:
        List of schema dictionaries with nested tables and columns:
        [
            {
                "schema": "public",
                "tables": [
                    {
                        "name": "customers",
                        "columns": [
                            {
                                "name": "id",
                                "type": "integer",
                                "nullable": false,
                                "default": "nextval('customers_id_seq')",
                                "max_length": null
                            }
                        ]
                    }
                ]
            }
        ]
    """
    # Check cache first
    cached = await RedisCache.get_schema()
    if cached is not None:
        logger.info("Returning cached schema info")
        return cached

    result: list[dict[str, Any]] = []

    pool = DatabasePool.get_pool()
    async with pool.acquire() as conn:
        for schema_name in settings.allowed_schemas:
            schema_info: dict[str, Any] = {"schema": schema_name, "tables": []}

            # Get all tables in schema
            tables = await conn.fetch(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = $1
                AND table_type IN ('BASE TABLE', 'VIEW')
                ORDER BY table_name
                """,
                schema_name,
            )

            for table_row in tables:
                table_name = table_row["table_name"]
                table_info: dict[str, Any] = {"name": table_name, "columns": []}

                # Get columns for this table
                columns = await conn.fetch(
                    """
                    SELECT 
                        column_name,
                        data_type,
                        is_nullable,
                        column_default,
                        character_maximum_length
                    FROM information_schema.columns
                    WHERE table_schema = $1
                    AND table_name = $2
                    ORDER BY ordinal_position
                    """,
                    schema_name,
                    table_name,
                )

                for col in columns:
                    table_info["columns"].append({
                        "name": col["column_name"],
                        "type": col["data_type"],
                        "nullable": col["is_nullable"] == "YES",
                        "default": col["column_default"],
                        "max_length": col["character_maximum_length"],
                    })

                schema_info["tables"].append(table_info)

            result.append(schema_info)

    logger.info(
        "Retrieved schema info: %d schemas, %d total tables",
        len(result),
        sum(len(s["tables"]) for s in result),
    )

    # Cache the result
    await RedisCache.set_schema(result)

    return result


async def get_schema_description() -> str:
    """
    Get a human-readable TEXT description of the entire schema.
    
    This format is optimized for feeding to LangChain/LLMs.
    
    Returns:
        Multi-line string describing the database schema:
        
        Schema: public
          Table: customers
            - id (integer, NOT NULL)
            - name (character varying, NOT NULL)
            - email (character varying, NULL)
            ...
    """
    schemas = await get_all_schemas()
    lines: list[str] = []

    for schema_info in schemas:
        schema_name = schema_info["schema"]
        lines.append(f"Schema: {schema_name}")

        for table in schema_info["tables"]:
            table_name = table["name"]
            lines.append(f"  Table: {table_name}")

            for column in table["columns"]:
                col_name = column["name"]
                col_type = column["type"]
                nullable = "NULL" if column["nullable"] else "NOT NULL"
                
                # Add max_length for character types
                if column["max_length"]:
                    col_type = f"{col_type}({column['max_length']})"
                
                # Add default if present
                default_str = ""
                if column["default"]:
                    default_str = f", DEFAULT {column['default']}"
                
                lines.append(f"    - {col_name} ({col_type}, {nullable}{default_str})")

        lines.append("")  # Blank line between schemas

    return "\n".join(lines).strip()


async def get_tables(schema: str = "public") -> list[dict[str, Any]]:
    """
    Get list of tables in a schema.

    Args:
        schema: Schema name to query (must be in allowed_schemas)

    Returns:
        List of table information dictionaries
    """
    if schema not in settings.allowed_schemas:
        raise ValueError(f"Schema '{schema}' is not allowed")

    pool = DatabasePool.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT table_name,
                   table_type,
                   (SELECT COUNT(*) 
                    FROM information_schema.columns c 
                    WHERE c.table_schema = t.table_schema 
                    AND c.table_name = t.table_name) as column_count
            FROM information_schema.tables t
            WHERE table_schema = $1
            AND table_type IN ('BASE TABLE', 'VIEW')
            ORDER BY table_name
            """,
            schema,
        )

    return [dict(row) for row in rows]


async def get_columns(table: str, schema: str = "public") -> list[dict[str, Any]]:
    """
    Get column information for a specific table.

    Args:
        table: Table name
        schema: Schema name (must be in allowed_schemas)

    Returns:
        List of column information dictionaries
    """
    if schema not in settings.allowed_schemas:
        raise ValueError(f"Schema '{schema}' is not allowed")

    pool = DatabasePool.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT column_name,
                   data_type,
                   udt_name,
                   is_nullable,
                   column_default,
                   character_maximum_length,
                   numeric_precision,
                   numeric_scale
            FROM information_schema.columns
            WHERE table_schema = $1
            AND table_name = $2
            ORDER BY ordinal_position
            """,
            schema,
            table,
        )

    return [dict(row) for row in rows]


async def get_primary_keys(table: str, schema: str = "public") -> list[str]:
    """
    Get primary key columns for a table.

    Args:
        table: Table name
        schema: Schema name (must be in allowed_schemas)

    Returns:
        List of primary key column names
    """
    if schema not in settings.allowed_schemas:
        raise ValueError(f"Schema '{schema}' is not allowed")

    pool = DatabasePool.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
            WHERE tc.constraint_type = 'PRIMARY KEY'
            AND tc.table_schema = $1
            AND tc.table_name = $2
            ORDER BY kcu.ordinal_position
            """,
            schema,
            table,
        )

    return [row["column_name"] for row in rows]


async def get_foreign_keys(table: str, schema: str = "public") -> list[dict[str, Any]]:
    """
    Get foreign key relationships for a table.

    Args:
        table: Table name
        schema: Schema name (must be in allowed_schemas)

    Returns:
        List of foreign key relationship dictionaries
    """
    if schema not in settings.allowed_schemas:
        raise ValueError(f"Schema '{schema}' is not allowed")

    pool = DatabasePool.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT
                kcu.column_name,
                ccu.table_schema AS foreign_table_schema,
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name,
                tc.constraint_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
            JOIN information_schema.constraint_column_usage ccu
                ON ccu.constraint_name = tc.constraint_name
                AND ccu.table_schema = tc.table_schema
            WHERE tc.constraint_type = 'FOREIGN KEY'
            AND tc.table_schema = $1
            AND tc.table_name = $2
            """,
            schema,
            table,
        )

    return [dict(row) for row in rows]


async def get_indexes(table: str, schema: str = "public") -> list[dict[str, Any]]:
    """
    Get indexes for a table.

    Args:
        table: Table name
        schema: Schema name (must be in allowed_schemas)

    Returns:
        List of index information dictionaries
    """
    if schema not in settings.allowed_schemas:
        raise ValueError(f"Schema '{schema}' is not allowed")

    pool = DatabasePool.get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT
                i.relname AS index_name,
                a.attname AS column_name,
                ix.indisunique AS is_unique,
                ix.indisprimary AS is_primary
            FROM pg_class t
            JOIN pg_index ix ON t.oid = ix.indrelid
            JOIN pg_class i ON i.oid = ix.indexrelid
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(ix.indkey)
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = $1
            AND t.relname = $2
            ORDER BY i.relname, a.attnum
            """,
            schema,
            table,
        )

    return [dict(row) for row in rows]


async def get_table_row_count(table: str, schema: str = "public") -> int:
    """
    Get approximate row count for a table (uses pg_stat).

    Args:
        table: Table name
        schema: Schema name (must be in allowed_schemas)

    Returns:
        Approximate row count
    """
    if schema not in settings.allowed_schemas:
        raise ValueError(f"Schema '{schema}' is not allowed")

    pool = DatabasePool.get_pool()
    async with pool.acquire() as conn:
        count = await conn.fetchval(
            """
            SELECT reltuples::bigint AS estimate
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = $1
            AND c.relname = $2
            """,
            schema,
            table,
        )

    return count or 0


async def get_full_schema_info(schema: str = "public") -> dict[str, Any]:
    """
    Get comprehensive schema information including all tables,
    columns, keys, and relationships.

    Args:
        schema: Schema name (must be in allowed_schemas)

    Returns:
        Dictionary with full schema information
    """
    if schema not in settings.allowed_schemas:
        raise ValueError(f"Schema '{schema}' is not allowed")

    tables = await get_tables(schema)
    schema_info: dict[str, Any] = {"schema": schema, "tables": []}

    for table_info in tables:
        table_name = table_info["table_name"]
        columns = await get_columns(table_name, schema)
        primary_keys = await get_primary_keys(table_name, schema)
        foreign_keys = await get_foreign_keys(table_name, schema)
        row_count = await get_table_row_count(table_name, schema)

        schema_info["tables"].append({
            "name": table_name,
            "type": table_info["table_type"],
            "columns": columns,
            "primary_keys": primary_keys,
            "foreign_keys": foreign_keys,
            "approximate_row_count": row_count,
        })

    return schema_info
