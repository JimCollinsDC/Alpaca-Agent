"""Integration tests for routing against mocked Alpaca broker."""

from pathlib import Path
from datetime import datetime, timezone

from app.config import Settings
from app.execution.order_router import OrderRouter
from app.risk.hard_limits import HardLimitEngine, TradeIntent
from app.state.ledger import Ledger


class FlakyBroker:
    """Broker mock that simulates transient submit failures before success."""

    def __init__(self) -> None:
        """Initialize broker mock with deterministic retry behavior."""
        self.calls = 0

    def get_account(self):
        """Return a minimal healthy account snapshot object."""
        return type(
            "Acct",
            (),
            {
                "status": "ACTIVE",
                "day_pnl": 0.0,
                "equity": 100000.0,
                "buying_power": 100000.0,
                "connected": True,
            },
        )()

    def list_positions(self):
        """Return no positions for this integration test."""
        return []

    def submit_order(self, order_req):
        """Fail twice then return a successful mock order object."""
        self.calls += 1
        if self.calls < 3:
            raise RuntimeError("temporary network error")
        return type(
            "Order",
            (),
            {
                "order_id": "oid-1",
                "client_order_id": order_req["client_order_id"],
                "symbol": order_req["symbol"],
                "side": order_req["side"],
                "qty": order_req["qty"],
                "status": "new",
                "type": "limit",
                "limit_price": order_req.get("limit_price"),
                "submitted_at": "2026-06-27T14:00:00+00:00",
                "filled_at": None,
            },
        )()


def test_retry_eventually_succeeds(tmp_path: Path) -> None:
    """Verify router retries transient broker failures and succeeds."""
    settings = Settings(
        ALPACA_BASE_URL="https://paper-api.alpaca.markets",
        db_path=tmp_path / "ledger.db",
    )
    ledger = Ledger(settings.db_path)
    router = OrderRouter(
        settings,
        ledger,
        HardLimitEngine(settings),
        FlakyBroker(),
    )

    intent = TradeIntent(
        timestamp=datetime.now(tz=timezone.utc).isoformat(),
        agent_id="signal",
        strategy_id="core",
        symbol="SPX 0DTE C",
        side="buy",
        qty=1,
        confidence=0.7,
        rationale="integration test",
        policy_version="policy-v1",
        metadata={"mark_price": "10", "limit_price": "10", "expiry_dte": "0"},
    )
    out = router.submit_intent(intent, safe_mode=False, kill_switch=False)
    assert out["accepted"] is True
