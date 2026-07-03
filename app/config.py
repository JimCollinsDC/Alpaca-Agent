"""Application settings and environment-backed configuration schema."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment or `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "spx-0dte-paper-agent"
    environment: Literal["dev", "test", "prod"] = "dev"
    timezone: str = "America/New_York"
    trade_symbol: str = Field(default="SPY", alias="TRADE_SYMBOL")
    agent_runtime: Literal[
        "local",
        "hermes",
        "openclaw",
        "alpaca_mcp",
    ] = "local"

    alpaca_mcp_bridge_command: str = Field(
        default="",
        alias="ALPACA_MCP_BRIDGE_COMMAND",
    )
    alpaca_mcp_timeout_seconds: int = Field(
        default=20,
        alias="ALPACA_MCP_TIMEOUT_SECONDS",
    )

    alpaca_api_key: str = Field(default="", alias="ALPACA_API_KEY")
    alpaca_secret_key: str = Field(default="", alias="ALPACA_SECRET_KEY")
    alpaca_base_url: str = Field(
        default="https://paper-api.alpaca.markets",
        alias="ALPACA_BASE_URL",
        description="Must be paper endpoint only",
    )

    db_path: Path = Path("data/ledger.db")
    allowed_underlyings: list[str] = Field(
        default_factory=lambda: ["SPX", "SPXW", "SPY"]
    )
    allowed_expiry_dte: list[int] = Field(default_factory=lambda: [0])

    hard_daily_loss_limit: float = 2500.0
    max_gross_exposure: float = 20000.0
    max_positions: int = 6
    max_order_notional: float = 5000.0
    stale_market_data_seconds: int = 10
    allow_after_hours: bool = Field(
        default=False,
        alias="ALLOW_AFTER_HOURS",
    )

    kill_switch_default: bool = False
    policy_version_default: str = "policy-v1"

    run_interval_seconds: int = 15
    watch_interval_seconds: int = 30
    learning_daily_cron: str = "30 16 * * 1-5"
    learning_weekly_cron: str = "0 9 * * SAT"

    @field_validator("alpaca_base_url")
    @classmethod
    def enforce_paper_url(cls, value: str) -> str:
        """Reject non-paper Alpaca endpoints for safety."""
        if "paper" not in value.lower():
            raise ValueError("Live Alpaca endpoints are forbidden")
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached settings and ensure database directory exists."""
    settings = Settings()
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    return settings
