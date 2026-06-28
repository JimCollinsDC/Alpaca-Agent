"""Regime detection utilities based on recent price dynamics."""

from __future__ import annotations

import numpy as np
import pandas as pd


class RegimeAgent:
    """Infers coarse market regime and stability scores."""

    def __init__(self, agent_id: str = "regime-agent") -> None:
        """Initialize regime agent identity metadata."""
        self.agent_id = agent_id

    def detect(self, price_series: pd.Series) -> str:
        """Classify recent prices as unknown/range/trend/reversion/high_vol."""
        if len(price_series) < 10:
            return "unknown"

        returns = price_series.pct_change().dropna()
        vol = float(returns.rolling(10).std().iloc[-1])
        trend = float((price_series.iloc[-1] / price_series.iloc[-10]) - 1.0)

        if vol > 0.015:
            return "high_vol"
        if abs(trend) < 0.002:
            return "range"
        if trend > 0:
            return "trend"
        return "reversion"

    def stability_score(self, regime_labels: list[str]) -> float:
        """Measure persistence as one minus normalized regime changes."""
        if not regime_labels:
            return 0.0
        changes = sum(
            1
            for i in range(1, len(regime_labels))
            if regime_labels[i] != regime_labels[i - 1]
        )
        return float(
            np.clip(1.0 - changes / max(1, len(regime_labels) - 1), 0.0, 1.0)
        )
