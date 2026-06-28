"""Unit tests for deterministic hard limit decisions."""

from app.config import Settings
from app.risk.hard_limits import (
    AccountSnapshot,
    HardLimitEngine,
    PositionSnapshot,
    TradeIntent,
)


def _settings() -> Settings:
    """Create settings constrained to Alpaca paper endpoint for tests."""
    return Settings(ALPACA_BASE_URL="https://paper-api.alpaca.markets")


def _intent(**kwargs) -> TradeIntent:
    """Build a default trade intent and allow field overrides."""
    base = {
        "timestamp": "2026-06-27T14:00:00+00:00",
        "agent_id": "signal",
        "strategy_id": "core",
        "symbol": "SPX 0DTE C",
        "side": "buy",
        "qty": 1,
        "confidence": 0.8,
        "rationale": "test rationale",
        "policy_version": "policy-v1",
        "metadata": {"mark_price": "10", "expiry_dte": "0"},
    }
    base.update(kwargs)
    return TradeIntent(**base)


def _account(**kwargs) -> AccountSnapshot:
    """Build a default account snapshot and allow field overrides."""
    base = {
        "account_status": "ACTIVE",
        "daily_pnl": 0.0,
        "gross_exposure": 0.0,
        "equity": 100000,
        "buying_power": 100000,
        "is_connected": True,
    }
    base.update(kwargs)
    return AccountSnapshot(**base)


def test_kill_switch_blocks_orders() -> None:
    """Ensure kill switch rejects all new order intents."""
    engine = HardLimitEngine(_settings())
    decision = engine.evaluate(
        _intent(),
        _account(),
        [],
        kill_switch=True,
        safe_mode=False,
    )
    assert not decision.allowed
    assert "kill_switch_enabled" in decision.reasons
    assert decision.safe_mode


def test_daily_loss_breach_forces_safe_mode() -> None:
    """Ensure daily loss breach flips decisions to safe mode."""
    s = _settings()
    engine = HardLimitEngine(s)
    decision = engine.evaluate(
        _intent(),
        _account(daily_pnl=-(s.hard_daily_loss_limit + 1)),
        [],
        kill_switch=False,
        safe_mode=False,
    )
    assert not decision.allowed
    assert decision.safe_mode
    assert decision.reduce_only


def test_whitelist_and_expiry_enforced() -> None:
    """Ensure symbol and expiry whitelist constraints are enforced."""
    engine = HardLimitEngine(_settings())
    decision = engine.evaluate(
        _intent(
            symbol="NDX 0DTE C",
            metadata={"mark_price": "10", "expiry_dte": "1"},
        ),
        _account(),
        [],
        kill_switch=False,
        safe_mode=False,
    )
    assert not decision.allowed
    assert "symbol_not_whitelisted" in decision.reasons
    assert "expiry_not_whitelisted" in decision.reasons


def test_safe_mode_reduce_only() -> None:
    """Allow only risk-reducing actions while safe mode is active."""
    engine = HardLimitEngine(_settings())
    positions = [
        PositionSnapshot(symbol="SPX 0DTE C", qty=1.0, market_value=1000.0)
    ]
    decision = engine.evaluate(
        _intent(side="sell"),
        _account(),
        positions,
        kill_switch=False,
        safe_mode=True,
    )
    assert decision.allowed

    blocked = engine.evaluate(
        _intent(side="buy"),
        _account(),
        positions,
        kill_switch=False,
        safe_mode=True,
    )
    assert not blocked.allowed
    assert "safe_mode_reduce_only_violation" in blocked.reasons
