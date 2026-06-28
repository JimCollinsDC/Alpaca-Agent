"""End-to-end simulation smoke test for a trading day."""

from pathlib import Path

from app.config import Settings
from app.main import Runtime


def test_full_day_simulation_runs(tmp_path: Path) -> None:
    """Verify repeated runtime cycles complete and expose policy status."""
    settings = Settings(
        ALPACA_BASE_URL="https://paper-api.alpaca.markets",
        db_path=tmp_path / "ledger.db",
        run_interval_seconds=0,
    )
    rt = Runtime(settings)
    for _ in range(20):
        rt.run_once()
    status = rt.status()
    assert "active_policy" in status
