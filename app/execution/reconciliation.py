"""Reconciliation logic for intent/order and position drift checks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ReconciliationResult:
    """Summary counts and symbols produced by reconciliation pass."""

    matched_orders: int
    unmatched_orders: int
    position_drift_symbols: list[str]


class ReconciliationEngine:
    """Compares intended activity with realized broker state."""

    def run(
        self,
        intents: list[dict[str, Any]],
        orders: list[dict[str, Any]],
        positions_expected: dict[str, float],
        positions_actual: dict[str, float],
    ) -> ReconciliationResult:
        """Compute matched/unmatched orders and position drift symbols."""
        intent_symbols = {i["symbol"] for i in intents}
        order_symbols = {o["symbol"] for o in orders}

        matched = len(intent_symbols & order_symbols)
        unmatched = max(0, len(intent_symbols - order_symbols))

        drifts: list[str] = []
        for symbol, expected_qty in positions_expected.items():
            actual_qty = positions_actual.get(symbol, 0.0)
            if round(actual_qty - expected_qty, 4) != 0:
                drifts.append(symbol)

        return ReconciliationResult(
            matched_orders=matched,
            unmatched_orders=unmatched,
            position_drift_symbols=sorted(set(drifts)),
        )
