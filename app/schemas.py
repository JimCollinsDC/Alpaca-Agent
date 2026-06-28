"""Pydantic schemas for API and persistence payload validation."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class OrderIntentSchema(BaseModel):
    """Schema for incoming order intent records."""

    timestamp: datetime
    agent_id: str
    strategy_id: str
    symbol: str
    side: str
    qty: float
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str
    policy_version: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class OrderSchema(BaseModel):
    """Schema for normalized broker order records."""

    order_id: str
    client_order_id: str
    symbol: str
    side: str
    qty: float
    type: str
    limit_price: float | None = None
    status: str
    submitted_at: datetime
    filled_at: datetime | None = None


class FillSchema(BaseModel):
    """Schema for fill events."""

    fill_id: str
    order_id: str
    qty: float
    price: float
    fee: float
    slippage: float


class PositionSchema(BaseModel):
    """Schema for position snapshots."""

    symbol: str
    qty: float
    avg_price: float
    market_value: float
    unrealized_pnl: float


class RiskEventSchema(BaseModel):
    """Schema for persisted risk events."""

    timestamp: datetime
    event_type: str
    severity: str
    action_taken: str
    details: dict[str, Any] = Field(default_factory=dict)


class PolicyVersionSchema(BaseModel):
    """Schema for policy version metadata."""

    version_id: str
    parent_version: str | None = None
    metrics: dict[str, Any]
    approval_state: str
    activated_at: datetime | None = None
