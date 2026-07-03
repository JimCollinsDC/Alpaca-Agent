"""Deterministic hard-risk limits and decision models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from app.config import Settings


@dataclass(frozen=True)
class TradeIntent:
    """Intent payload consumed by the hard limit engine."""

    timestamp: str
    agent_id: str
    strategy_id: str
    symbol: str
    side: str
    qty: float
    confidence: float
    rationale: str
    policy_version: str
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PositionSnapshot:
    """Minimal position state required for risk checks."""

    symbol: str
    qty: float
    market_value: float


@dataclass(frozen=True)
class AccountSnapshot:
    """Minimal account state required for risk checks."""

    account_status: str
    daily_pnl: float
    gross_exposure: float
    equity: float
    buying_power: float
    is_connected: bool


@dataclass(frozen=True)
class RiskDecision:
    """Result of hard-limit evaluation for a trade intent."""

    allowed: bool
    reasons: list[str]
    safe_mode: bool
    reduce_only: bool


class HardLimitEngine:
    """Evaluates intents against immutable hard constraints."""

    def __init__(self, settings: Settings) -> None:
        """Store settings used to evaluate deterministic guardrails."""
        self.settings = settings

    def evaluate(
        self,
        intent: TradeIntent,
        account: AccountSnapshot,
        positions: Iterable[PositionSnapshot],
        kill_switch: bool,
        safe_mode: bool,
    ) -> RiskDecision:
        """Return allow/deny decision with reasons and safety flags."""
        reasons: list[str] = []
        reduce_only = safe_mode

        if kill_switch:
            reasons.append("kill_switch_enabled")

        if "active" not in account.account_status.lower():
            reasons.append("account_not_active")
        if not account.is_connected:
            reasons.append("broker_connectivity_down")

        if account.daily_pnl <= -abs(self.settings.hard_daily_loss_limit):
            reasons.append("daily_loss_limit_breached")
            safe_mode = True
            reduce_only = True

        if account.gross_exposure >= self.settings.max_gross_exposure:
            reasons.append("max_gross_exposure_breached")
            safe_mode = True
            reduce_only = True

        pos_list = list(positions)
        open_symbols = {p.symbol for p in pos_list if abs(p.qty) > 0}
        if (
            intent.symbol not in open_symbols
            and len(open_symbols) >= self.settings.max_positions
        ):
            reasons.append("max_positions_reached")

        if (
            intent.symbol.split(" ")[0]
            not in self.settings.allowed_underlyings
        ):
            reasons.append("symbol_not_whitelisted")

        expiry_dte = int(float(intent.metadata.get("expiry_dte", "0") or 0))
        if expiry_dte not in self.settings.allowed_expiry_dte:
            reasons.append("expiry_not_whitelisted")

        est_notional = abs(intent.qty) * float(
            intent.metadata.get("mark_price", "0") or 0
        )
        if est_notional > self.settings.max_order_notional:
            reasons.append("max_order_notional_exceeded")

        if intent.confidence < 0.0 or intent.confidence > 1.0:
            reasons.append("invalid_confidence")
        if not intent.rationale.strip():
            reasons.append("missing_rationale")

        if reduce_only and not self._is_reduce_only(intent, pos_list):
            reasons.append("safe_mode_reduce_only_violation")

        if reasons:
            safe_mode = True
            reduce_only = True

        allowed = len(reasons) == 0
        return RiskDecision(
            allowed=allowed,
            reasons=reasons,
            safe_mode=safe_mode,
            reduce_only=reduce_only,
        )

    @staticmethod
    def _is_reduce_only(
        intent: TradeIntent,
        positions: list[PositionSnapshot],
    ) -> bool:
        """Check whether intent reduces existing position exposure."""
        symbol_pos = next(
            (p for p in positions if p.symbol == intent.symbol),
            None,
        )
        if symbol_pos is None:
            return False
        if symbol_pos.qty > 0 and intent.side.lower() == "sell":
            return True
        if symbol_pos.qty < 0 and intent.side.lower() == "buy":
            return True
        return False
