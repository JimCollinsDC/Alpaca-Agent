"""Signal agent that creates candidate intents from regime context."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np

from app.risk.hard_limits import TradeIntent


class SignalAgent:
    """Generates constrained trade intents from market state."""

    def __init__(self, agent_id: str = "signal-agent") -> None:
        """Initialize signal agent identity metadata."""
        self.agent_id = agent_id

    def generate(
        self,
        strategy_id: str,
        policy_version: str,
        symbol: str,
        mark_price: float,
        regime: str,
    ) -> TradeIntent | None:
        """Create a single intent when mark price is valid."""
        if mark_price <= 0:
            return None

        confidence = float(
            np.clip(
                0.55 + (0.1 if regime == "trend" else -0.05),
                0.0,
                1.0,
            )
        )
        side = "buy" if regime in {"trend", "reversion"} else "sell"

        rationale = (
            f"regime={regime}; mark_price={mark_price:.2f}; "
            f"policy={policy_version}"
        )
        return TradeIntent(
            timestamp=datetime.now(tz=timezone.utc).isoformat(),
            agent_id=self.agent_id,
            strategy_id=strategy_id,
            symbol=symbol,
            side=side,
            qty=1.0,
            confidence=confidence,
            rationale=rationale,
            policy_version=policy_version,
            metadata={
                "mark_price": f"{mark_price:.2f}",
                "limit_price": f"{mark_price:.2f}",
                "regime": regime,
                "expiry_dte": "0",
            },
        )
