"""Regression tests for policy promotion and rollback behavior."""

from pathlib import Path

from app.config import Settings
from app.state.ledger import Ledger
from app.state.policy_registry import PolicyRegistry


def test_policy_promotion_and_rejection(tmp_path: Path) -> None:
    """Validate both successful promotion and failed candidate rejection."""
    settings = Settings(
        ALPACA_BASE_URL="https://paper-api.alpaca.markets",
        db_path=tmp_path / "ledger.db",
    )
    registry = PolicyRegistry(Ledger(settings.db_path))

    ok, reasons = registry.promote_policy(
        "policy-good",
        {
            "oos_sharpe": 1.3,
            "max_drawdown": 0.1,
            "bootstrap_significance": 0.96,
            "turnover": 1.2,
            "cost_leakage_bps": 8.0,
            "regime_stability": 0.8,
        },
    )
    assert ok
    assert not reasons

    ok2, reasons2 = registry.promote_policy(
        "policy-bad",
        {
            "oos_sharpe": 0.2,
            "max_drawdown": 0.4,
            "bootstrap_significance": 0.5,
            "turnover": 10,
            "cost_leakage_bps": 200,
            "regime_stability": 0.1,
        },
    )
    assert not ok2
    assert len(reasons2) > 0


def test_rollback(tmp_path: Path) -> None:
    """Ensure rollback updates active policy to the requested version."""
    settings = Settings(
        ALPACA_BASE_URL="https://paper-api.alpaca.markets",
        db_path=tmp_path / "ledger.db",
    )
    registry = PolicyRegistry(Ledger(settings.db_path))
    registry.rollback_to("policy-prev")
    assert registry.current_policy_id() == "policy-prev"
