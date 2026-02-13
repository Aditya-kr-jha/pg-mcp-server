"""
Redis caching layer for pg-mcp-server.

Provides three cache categories:
  - Schema cache:   database schema metadata
  - Query cache:    SQL query execution results
  - NL-to-SQL cache: natural-language → SQL mappings

All public methods are fault-tolerant — if Redis is unavailable the
application continues without caching (returns None / silently skips writes).
"""

import hashlib
import json
import logging
from typing import Any, ClassVar

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)


class RedisCache:
    """Async Redis cache with typed helpers for schema, query, and NL-SQL data."""

    _client: ClassVar[aioredis.Redis | None] = None

    # ── Connection lifecycle ─────────────────────────────────────────────

    @classmethod
    async def get_client(cls) -> aioredis.Redis:
        """
        Create or return the singleton async Redis client.

        Raises:
            redis.ConnectionError: If Redis is unreachable.
        """
        if cls._client is not None:
            return cls._client

        cls._client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
        )

        # Verify connectivity
        await cls._client.ping()
        logger.info("Redis client connected: %s", settings.redis_url)
        return cls._client

    @classmethod
    async def close(cls) -> None:
        """Close the Redis connection gracefully."""
        if cls._client is not None:
            await cls._client.aclose()
            cls._client = None
            logger.info("Redis client closed")

    @classmethod
    def is_connected(cls) -> bool:
        """Return True if a Redis client is currently initialised."""
        return cls._client is not None

    # ── Key helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _make_key(prefix: str, value: str) -> str:
        """
        Build a deterministic cache key.

        Format: ``mcp:{prefix}:{sha256_first_16_chars}``
        """
        digest = hashlib.sha256(value.encode()).hexdigest()[:16]
        return f"mcp:{prefix}:{digest}"

    # ── Schema cache ─────────────────────────────────────────────────────

    @classmethod
    async def get_schema(cls) -> list[dict[str, Any]] | None:
        """Return cached schema list, or *None* on miss / error."""
        try:
            if cls._client is None:
                return None
            data = await cls._client.get("mcp:schema:all")
            if data is not None:
                logger.debug("Schema cache hit")
                return json.loads(data)
            return None
        except Exception:
            logger.warning("Redis get_schema failed", exc_info=True)
            return None

    @classmethod
    async def set_schema(
        cls,
        schemas: list[dict[str, Any]],
        ttl: int | None = None,
    ) -> None:
        """Write schema data to cache."""
        try:
            if cls._client is None:
                return
            ttl = ttl or settings.schema_cache_ttl
            await cls._client.set(
                "mcp:schema:all",
                json.dumps(schemas, default=str),
                ex=ttl,
            )
            logger.debug("Schema cached (ttl=%ds)", ttl)
        except Exception:
            logger.warning("Redis set_schema failed", exc_info=True)

    # ── Query-result cache ───────────────────────────────────────────────

    @classmethod
    async def get_query_result(cls, sql: str) -> dict[str, Any] | None:
        """Return cached query result dict, or *None* on miss / error."""
        try:
            if cls._client is None:
                return None
            key = cls._make_key("query", sql)
            data = await cls._client.get(key)
            if data is not None:
                logger.debug("Query cache hit: %s", key)
                return json.loads(data)
            return None
        except Exception:
            logger.warning("Redis get_query_result failed", exc_info=True)
            return None

    @classmethod
    async def set_query_result(
        cls,
        sql: str,
        result: dict[str, Any],
        ttl: int | None = None,
    ) -> None:
        """Cache a query result dict."""
        try:
            if cls._client is None:
                return
            ttl = ttl or settings.query_cache_ttl
            key = cls._make_key("query", sql)
            await cls._client.set(
                key,
                json.dumps(result, default=str),
                ex=ttl,
            )
            logger.debug("Query result cached: %s (ttl=%ds)", key, ttl)
        except Exception:
            logger.warning("Redis set_query_result failed", exc_info=True)

    # ── NL-to-SQL cache ──────────────────────────────────────────────────

    @classmethod
    async def get_nl_sql(cls, question: str) -> str | None:
        """Return cached SQL for a question, or *None* on miss / error."""
        try:
            if cls._client is None:
                return None
            normalised = " ".join(question.lower().split())
            key = cls._make_key("nl_sql", normalised)
            data = await cls._client.get(key)
            if data is not None:
                logger.debug("NL-to-SQL cache hit: %s", key)
                return data
            return None
        except Exception:
            logger.warning("Redis get_nl_sql failed", exc_info=True)
            return None

    @classmethod
    async def set_nl_sql(
        cls,
        question: str,
        sql: str,
        ttl: int | None = None,
    ) -> None:
        """Cache a natural-language → SQL mapping."""
        try:
            if cls._client is None:
                return
            ttl = ttl or settings.nl_sql_cache_ttl
            normalised = " ".join(question.lower().split())
            key = cls._make_key("nl_sql", normalised)
            await cls._client.set(key, sql, ex=ttl)
            logger.debug("NL-to-SQL cached: %s (ttl=%ds)", key, ttl)
        except Exception:
            logger.warning("Redis set_nl_sql failed", exc_info=True)
