"""Policy lifecycle registry with promotion gates and rollback hooks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.state.ledger import Ledger


@dataclass(frozen=True)
class PolicyValidationGate:
    """Thresholds used to validate candidate policy metrics."""

    min_oos_sharpe: float = 1.0
    max_drawdown: float = 0.15
    min_bootstrap_significance: float = 0.95
    max_turnover: float = 2.5
    max_cost_leakage_bps: float = 15.0
    min_regime_stability: float = 0.7


class PolicyRegistry:
    """Manages policy candidate validation, promotion, and rollback."""

    def __init__(
        self,
        ledger: Ledger,
        gates: PolicyValidationGate | None = None,
    ) -> None:
        """Initialize registry with ledger and validation gates."""
        self.ledger = ledger
        self.gates = gates or PolicyValidationGate()

    def current_policy(self) -> dict[str, Any] | None:
        """Return latest policy row from ledger."""
        return self.ledger.latest_policy()

    def current_policy_id(self) -> str | None:
        """Return active policy version id from state."""
        active = self.ledger.get_state("active_policy", default={})
        if isinstance(active, dict):
            return active.get("version_id")
        return None

    def validate_candidate(
        self,
        metrics: dict[str, Any],
    ) -> tuple[bool, list[str]]:
        """Validate candidate metrics against configured gates."""
        reasons: list[str] = []
        if metrics.get("oos_sharpe", 0.0) < self.gates.min_oos_sharpe:
            reasons.append("oos_sharpe below threshold")
        if metrics.get("max_drawdown", 1.0) > self.gates.max_drawdown:
            reasons.append("max_drawdown above threshold")
        if (
            metrics.get("bootstrap_significance", 0.0)
            < self.gates.min_bootstrap_significance
        ):
            reasons.append("bootstrap_significance below threshold")
        if metrics.get("turnover", 999.0) > self.gates.max_turnover:
            reasons.append("turnover above threshold")
        if (
            metrics.get("cost_leakage_bps", 999.0)
            > self.gates.max_cost_leakage_bps
        ):
            reasons.append("cost leakage above threshold")
        if (
            metrics.get("regime_stability", 0.0)
            < self.gates.min_regime_stability
        ):
            reasons.append("regime stability below threshold")
        return len(reasons) == 0, reasons

    def register_candidate(
        self,
        version_id: str,
        parent_version: str | None,
        metrics: dict[str, Any],
        notes: str = "",
    ) -> None:
        """Register candidate policy metadata in pending state."""
        self.ledger.record_policy_version(
            version_id=version_id,
            parent_version=parent_version,
            metrics=metrics,
            approval_state="candidate",
            activated_at=None,
            notes=notes,
        )

    def promote_policy(
        self,
        version_id: str,
        metrics: dict[str, Any],
    ) -> tuple[bool, list[str]]:
        """Attempt promotion and return success with rejection reasons."""
        ok, reasons = self.validate_candidate(metrics)
        if not ok:
            self.ledger.record_policy_version(
                version_id=version_id,
                parent_version=self.current_policy_id(),
                metrics=metrics,
                approval_state="rejected",
                activated_at=None,
                notes="; ".join(reasons),
            )
            return False, reasons

        activated_at = datetime.now(tz=timezone.utc).isoformat()
        self.ledger.record_policy_version(
            version_id=version_id,
            parent_version=self.current_policy_id(),
            metrics=metrics,
            approval_state="active",
            activated_at=activated_at,
            notes="promoted",
        )
        self.ledger.set_state(
            "active_policy",
            {"version_id": version_id, "activated_at": activated_at},
        )
        return True, []

    def rollback_to(self, version_id: str) -> None:
        """Set active policy pointer to prior stable version."""
        self.ledger.set_state(
            "active_policy",
            {
                "version_id": version_id,
                "activated_at": datetime.now(tz=timezone.utc).isoformat(),
                "rollback": True,
            },
        )

    def auto_demote_if_underperforming(
        self,
        rolling_metrics: dict[str, Any],
    ) -> bool:
        """Rollback automatically when rolling metrics breach limits."""
        drawdown = rolling_metrics.get("rolling_drawdown", 0.0)
        regret = rolling_metrics.get("policy_regret", 0.0)
        if drawdown > self.gates.max_drawdown or regret > 0.2:
            previous = self.ledger.get_state("last_stable_policy", default={})
            if isinstance(previous, dict) and previous.get("version_id"):
                self.rollback_to(previous["version_id"])
                return True
        return False
