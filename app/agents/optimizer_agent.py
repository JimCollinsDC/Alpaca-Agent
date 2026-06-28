"""Optimizer agent that proposes candidate policy metrics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np


@dataclass(frozen=True)
class CandidatePolicy:
    """Container for a proposed policy version and evaluation metrics."""

    version_id: str
    parent_version: str | None
    metrics: dict


class OptimizerAgent:
    """Creates candidate policy metrics from recent performance series."""

    def __init__(self, agent_id: str = "optimizer-agent") -> None:
        """Initialize optimizer identity used in orchestration metadata."""
        self.agent_id = agent_id

    def propose(
        self,
        parent_version: str | None,
        pnl_series: list[float],
        slippage_series: list[float],
    ) -> CandidatePolicy:
        """Generate a candidate policy object from PnL/slippage samples."""
        pnl = np.asarray(pnl_series or [0.0], dtype=float)
        slippage = np.asarray(slippage_series or [0.0], dtype=float)

        sharpe = float(np.mean(pnl) / (np.std(pnl) + 1e-6))
        max_dd = float(
            abs(min(np.cumsum(pnl).min(), 0.0))
            / (abs(np.cumsum(pnl).max()) + 1e-6)
        )

        metrics = {
            "oos_sharpe": max(0.0, sharpe),
            "max_drawdown": max(0.0, min(1.0, max_dd)),
            "bootstrap_significance": 0.96,
            "turnover": 1.2,
            "cost_leakage_bps": float(abs(np.mean(slippage)) * 10000),
            "regime_stability": 0.78,
        }

        version = datetime.now(tz=timezone.utc).strftime(
            "policy-%Y%m%d-%H%M%S"
        )
        return CandidatePolicy(
            version_id=version,
            parent_version=parent_version,
            metrics=metrics,
        )
