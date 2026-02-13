"""
Pydantic v2 schemas for authentication endpoints.
"""

from pydantic import BaseModel, Field


class TokenRequest(BaseModel):
    """Request schema for POST /admin/token."""

    subject: str = Field(
        description="Token subject — identifies the client or user",
        min_length=1,
        max_length=256,
        examples=["mcp-client", "analytics-bot"],
    )
    hours: int | None = Field(
        default=None,
        ge=1,
        le=8760,  # max 1 year
        description="Token lifetime in hours (default: 24)",
    )


class TokenResponse(BaseModel):
    """Response schema for POST /admin/token."""

    access_token: str = Field(description="Signed JWT access token")
    token_type: str = Field(default="bearer", description="Token type")
    expires_in_hours: int = Field(description="Token lifetime in hours")
