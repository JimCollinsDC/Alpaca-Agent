"""Evaluator agent for daily execution-quality scoring."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class EvaluationResult:
    """Daily evaluation outputs used by the learning loop."""

    avg_slippage: float
    pnl: float
    risk_event_count: int
    decision_quality: float


class EvaluatorAgent:
    """Computes compact quality metrics from fills and risk events."""

    def __init__(self, agent_id: str = "evaluator-agent") -> None:
        """Initialize evaluator identity used in logs and state."""
        self.agent_id = agent_id

    def evaluate_day(
        self,
        fills: list[dict],
        risk_events: list[dict],
        pnl: float,
    ) -> EvaluationResult:
        """Score one day using PnL, slippage, and risk-event penalties."""
        slippage = [float(f.get("slippage", 0.0)) for f in fills]
        avg_slippage = float(np.mean(slippage)) if slippage else 0.0
        risk_penalty = min(1.0, 0.03 * len(risk_events))
        pnl_score = float(np.tanh(pnl / 2000.0))
        decision_quality = max(
            0.0,
            (0.5 + 0.5 * pnl_score)
            - risk_penalty
            - min(0.2, abs(avg_slippage) / 0.5),
        )
        return EvaluationResult(
            avg_slippage=avg_slippage,
            pnl=pnl,
            risk_event_count=len(risk_events),
            decision_quality=decision_quality,
        )
