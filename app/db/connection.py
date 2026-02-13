"""
DatabasePool: Singleton async connection pool using asyncpg.
"""

from typing import Awaitable, cast

import asyncpg
import logging

from app.config import settings

logger = logging.getLogger(__name__)


class DatabasePool:
    """
    Singleton async connection pool manager for PostgreSQL.
    
    Usage:
        await DatabasePool.initialize()
        pool = DatabasePool.get_pool()
        async with pool.acquire() as conn:
            result = await conn.fetch("SELECT * FROM users")
        await DatabasePool.close()
    """

    _pool: asyncpg.Pool | None = None

    @classmethod
    async def initialize(cls) -> asyncpg.Pool:
        """
        Initialize the database connection pool.
        
        Creates the pool using settings from config.py and verifies
        the connection with SELECT version().
        
        Returns:
            The initialized asyncpg.Pool instance.
            
        Raises:
            RuntimeError: If pool creation fails.
        """
        if cls._pool is not None:
            logger.warning("Pool already initialized, returning existing pool")
            return cls._pool

        logger.info(
            "Creating PostgreSQL connection pool: host=%s, port=%d, database=%s, "
            "min_size=%d, max_size=%d",
            settings.pg_host,
            settings.pg_port,
            settings.pg_database,
            settings.pg_pool_min_size,
            settings.pg_pool_max_size,
        )

        try:
            cls._pool = await cast(
                Awaitable[asyncpg.Pool],
                asyncpg.create_pool(
                    host=settings.pg_host,
                    port=settings.pg_port,
                    user=settings.pg_user,
                    password=settings.pg_password.get_secret_value(),
                    database=settings.pg_database,
                    min_size=settings.pg_pool_min_size,
                    max_size=settings.pg_pool_max_size,
                    command_timeout=settings.pg_statement_timeout_ms / 1000,
                ),
            )

            # Verify connection
            async with cls._pool.acquire() as conn:
                version = await conn.fetchval("SELECT version()")
                logger.info("PostgreSQL connection verified: %s", version)

            logger.info("PostgreSQL connection pool created successfully")
            return cls._pool

        except Exception as e:
            logger.error("Failed to create PostgreSQL connection pool: %s", str(e))
            cls._pool = None
            raise RuntimeError(f"Failed to initialize database pool: {e}") from e

    @classmethod
    def get_pool(cls) -> asyncpg.Pool:
        """
        Get the existing connection pool.
        
        Returns:
            The asyncpg.Pool instance.
            
        Raises:
            RuntimeError: If pool is not initialized.
        """
        if cls._pool is None:
            raise RuntimeError(
                "Database pool not initialized. Call DatabasePool.initialize() first."
            )
        return cls._pool

    @classmethod
    async def close(cls) -> None:
        """
        Close all connections in the pool.
        
        Should be called during application shutdown.
        """
        if cls._pool is not None:
            logger.info("Closing PostgreSQL connection pool")
            await cls._pool.close()
            cls._pool = None
            logger.info("PostgreSQL connection pool closed")
        else:
            logger.warning("No pool to close - pool was not initialized")

    @classmethod
    async def acquire(cls) -> asyncpg.pool.PoolAcquireContext:
        """
        Acquire a connection from the pool.
        
        Returns:
            Connection context manager.
            
        Usage:
            async with DatabasePool.acquire() as conn:
                await conn.fetch("SELECT 1")
        """
        pool = cls.get_pool()
        return pool.acquire()

    @classmethod
    async def check_health(cls) -> bool:
        """
        Check if the database connection is healthy.
        
        Returns:
            True if connection is successful, False otherwise.
        """
        try:
            pool = cls.get_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return True
        except Exception as e:
            logger.error("Database health check failed: %s", str(e))
            return False
