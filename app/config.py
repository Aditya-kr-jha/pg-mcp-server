"""
Centralized configuration using pydantic-settings.
All settings are loaded from environment variables or .env file.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve .env relative to this file's directory (app/),
# so it works regardless of CWD (e.g. inside Docker containers).
_CONFIG_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(_CONFIG_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ─────────────────────────────────────────────────────────────────────────
    # PostgreSQL Configuration
    # ─────────────────────────────────────────────────────────────────────────
    pg_host: str = Field(default="localhost", description="PostgreSQL host")
    pg_port: int = Field(default=5432, description="PostgreSQL port")
    pg_user: str = Field(default="pgmcp", description="PostgreSQL username")
    pg_password: SecretStr = Field(
        default=SecretStr(""), description="PostgreSQL password"
    )
    pg_database: str = Field(default="pgmcp_db", description="PostgreSQL database name")
    pg_pool_min_size: int = Field(
        default=5, description="Minimum connection pool size"
    )
    pg_pool_max_size: int = Field(
        default=20, description="Maximum connection pool size"
    )
    pg_statement_timeout_ms: int = Field(
        default=30000, description="Statement timeout in milliseconds"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # Redis Configuration
    # ─────────────────────────────────────────────────────────────────────────
    redis_url: str = Field(
        default="redis://localhost:6379/0", description="Redis connection URL"
    )
    cache_ttl_seconds: int = Field(
        default=300, description="Default cache TTL in seconds"
    )
    schema_cache_ttl: int = Field(
        default=3600, description="Schema cache TTL in seconds"
    )
    query_cache_ttl: int = Field(
        default=300, description="Query result cache TTL in seconds"
    )
    nl_sql_cache_ttl: int = Field(
        default=600, description="NL-to-SQL mapping cache TTL in seconds"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # LLM Configuration
    # ─────────────────────────────────────────────────────────────────────────
    openai_api_key: SecretStr = Field(
        default=SecretStr(""), description="OpenAI API key"
    )
    llm_model: str = Field(default="gpt-4o", description="LLM model name")
    llm_temperature: float = Field(
        default=0.0, ge=0.0, le=2.0, description="LLM temperature"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # Security Configuration
    # ─────────────────────────────────────────────────────────────────────────
    jwt_secret: SecretStr = Field(
        default=SecretStr("change-me-in-production"),
        description="Secret key for JWT signing",
    )
    jwt_algorithm: str = Field(
        default="HS256", description="JWT signing algorithm"
    )
    allowed_schemas: list[str] = Field(
        default=["public"], description="Allowed PostgreSQL schemas"
    )
    read_only: bool = Field(
        default=True, description="Enforce read-only mode for all queries"
    )
    max_rows: int = Field(
        default=1000, description="Maximum rows returned per query"
    )

    # ─────────────────────────────────────────────────────────────────────────
    # Server Configuration
    # ─────────────────────────────────────────────────────────────────────────
    host: str = Field(default="127.0.0.1", description="Server host")
    port: int = Field(default=8000, description="Server port")
    log_level: Literal["debug", "info", "warning", "error", "critical"] = Field(
        default="info", description="Logging level"
    )

    @property
    def pg_dsn(self) -> str:
        """Build PostgreSQL DSN from individual settings."""
        return (
            f"postgresql+asyncpg://{self.pg_user}:{self.pg_password.get_secret_value()}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_database}"
        )

    @property
    def pg_asyncpg_dsn(self) -> str:
        """Build asyncpg-compatible DSN (without driver prefix)."""
        return (
            f"postgresql://{self.pg_user}:{self.pg_password.get_secret_value()}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_database}"
        )


@lru_cache
def get_settings() -> Settings:
    """
    Get cached settings instance.
    Use this function to access settings throughout the application.
    """
    return Settings()


# Global settings instance for convenience
settings = get_settings()
