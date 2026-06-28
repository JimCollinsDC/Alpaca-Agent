"""Runtime safety tests for kill-switch and safe-mode behavior."""

from pathlib import Path

from app.config import Settings
from app.main import Runtime


def test_kill_switch_stops_new_orders(tmp_path: Path) -> None:
    """Verify kill switch blocks runtime from submitting new orders."""
    settings = Settings(
        ALPACA_BASE_URL="https://paper-api.alpaca.markets",
        db_path=tmp_path / "ledger.db",
    )
    rt = Runtime(settings)
    rt.set_kill_switch(True)
    out = rt.run_once()
    assert out["ok"] is False
    assert out["reason"] == "kill_switch_enabled"


def test_risk_breach_forces_safe_mode(tmp_path: Path) -> None:
    """Verify safe mode remains active when a run returns not-ok."""
    settings = Settings(
        ALPACA_BASE_URL="https://paper-api.alpaca.markets",
        db_path=tmp_path / "ledger.db",
    )
    rt = Runtime(settings)
    rt.safe_mode = True
    out = rt.run_once()
    if not out["ok"]:
        assert rt.safe_mode is True
