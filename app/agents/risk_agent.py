"""Risk agent adapter that delegates checks to hard limits."""

from __future__ import annotations

from app.risk.hard_limits import (
    AccountSnapshot,
    HardLimitEngine,
    PositionSnapshot,
    RiskDecision,
    TradeIntent,
)


class RiskAgent:
    """Runs deterministic pre-trade risk validation for intents."""

    def __init__(
        self,
        engine: HardLimitEngine,
        agent_id: str = "risk-agent",
    ) -> None:
        """Initialize risk engine dependency and agent identity."""
        self.engine = engine
        self.agent_id = agent_id

    def validate(
        self,
        intent: TradeIntent,
        account: AccountSnapshot,
        positions: list[PositionSnapshot],
        kill_switch: bool,
        safe_mode: bool,
    ) -> RiskDecision:
        """Evaluate intent against hard limits and operational flags."""
        return self.engine.evaluate(
            intent=intent,
            account=account,
            positions=positions,
            kill_switch=kill_switch,
            safe_mode=safe_mode,
        )
