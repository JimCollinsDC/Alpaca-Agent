"""Portfolio agent that computes exposure and unrealized PnL snapshots."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PortfolioSnapshot:
    """Aggregated portfolio totals used by status and telemetry."""

    gross_exposure: float
    net_exposure: float
    unrealized_pnl: float
    position_count: int


class PortfolioAgent:
    """Computes portfolio-level statistics from position records."""

    def __init__(self, agent_id: str = "portfolio-agent") -> None:
        """Initialize portfolio agent identity metadata."""
        self.agent_id = agent_id

    def snapshot(self, positions: list[dict]) -> PortfolioSnapshot:
        """Aggregate exposure, PnL, and position count from raw positions."""
        gross = sum(abs(float(p.get("market_value", 0.0))) for p in positions)
        net = sum(float(p.get("market_value", 0.0)) for p in positions)
        upnl = sum(float(p.get("unrealized_pnl", 0.0)) for p in positions)
        count = sum(1 for p in positions if abs(float(p.get("qty", 0.0))) > 0)
        return PortfolioSnapshot(
            gross_exposure=gross,
            net_exposure=net,
            unrealized_pnl=upnl,
            position_count=count,
        )
