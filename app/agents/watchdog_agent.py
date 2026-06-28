"""Watchdog agent for runtime health and safe-mode decisions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WatchdogStatus:
    """Health and safety result produced by watchdog checks."""

    healthy: bool
    safe_mode: bool
    reasons: list[str]


class WatchdogAgent:
    """Evaluates latency/error/policy drift and suggests safe mode."""

    def __init__(
        self,
        latency_threshold_ms: int = 1500,
        max_error_rate: float = 0.05,
        agent_id: str = "watchdog-agent",
    ) -> None:
        """Initialize thresholds and watchdog identity metadata."""
        self.latency_threshold_ms = latency_threshold_ms
        self.max_error_rate = max_error_rate
        self.agent_id = agent_id

    def evaluate(
        self,
        latency_ms: float,
        error_rate: float,
        policy_drift: float,
    ) -> WatchdogStatus:
        """Assess health signals and return watchdog status."""
        reasons: list[str] = []
        safe_mode = False

        if latency_ms > self.latency_threshold_ms:
            reasons.append("latency_breach")
        if error_rate > self.max_error_rate:
            reasons.append("error_rate_breach")
            safe_mode = True
        if policy_drift > 0.2:
            reasons.append("policy_drift_breach")

        return WatchdogStatus(
            healthy=len(reasons) == 0,
            safe_mode=safe_mode,
            reasons=reasons,
        )
