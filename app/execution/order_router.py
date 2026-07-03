"""Order routing with pre-trade risk gating and retry handling."""

from __future__ import annotations

import hashlib
import time
from dataclasses import asdict
from datetime import datetime, timezone

from app.broker.alpaca_client import PaperAlpacaClient
from app.config import Settings
from app.risk.hard_limits import (
    AccountSnapshot,
    HardLimitEngine,
    PositionSnapshot,
    TradeIntent,
)
from app.state.ledger import Ledger


def _utc_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(tz=timezone.utc).isoformat()


class OrderRouter:
    """Routes intents to broker orders with deterministic checks."""

    def __init__(
        self,
        settings: Settings,
        ledger: Ledger,
        risk_engine: HardLimitEngine,
        broker: PaperAlpacaClient,
    ) -> None:
        """Initialize router dependencies for risk and persistence."""
        self.settings = settings
        self.ledger = ledger
        self.risk_engine = risk_engine
        self.broker = broker

    def _client_order_id(self, intent: TradeIntent) -> str:
        """Build deterministic client order id for idempotency checks."""
        bucket = intent.timestamp[:16]
        raw = (
            f"{intent.agent_id}|{intent.strategy_id}|{intent.symbol}|"
            f"{intent.side}|{intent.qty}|{bucket}"
        )
        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]
        return f"spx0dte-{digest}"

    def _duplicate_intent(self, client_order_id: str) -> bool:
        """Check ledger open orders for duplicate client order id."""
        open_orders = self.ledger.fetch_open_orders()
        return any(
            o["client_order_id"] == client_order_id
            for o in open_orders
        )

    def submit_intent(
        self,
        intent: TradeIntent,
        safe_mode: bool = False,
        kill_switch: bool = False,
    ) -> dict:
        """Validate and submit one intent, returning acceptance details."""
        self.ledger.record_order_intent(asdict(intent))

        account = self.broker.get_account()
        broker_positions = self.broker.list_positions()
        acct = AccountSnapshot(
            account_status=account.status,
            daily_pnl=account.day_pnl,
            gross_exposure=sum(
                abs(p["market_value"]) for p in broker_positions
            ),
            equity=account.equity,
            buying_power=account.buying_power,
            is_connected=account.connected,
        )
        positions = [
            PositionSnapshot(
                symbol=p["symbol"],
                qty=float(p["qty"]),
                market_value=float(p["market_value"]),
            )
            for p in broker_positions
        ]

        risk = self.risk_engine.evaluate(
            intent=intent,
            account=acct,
            positions=positions,
            kill_switch=kill_switch,
            safe_mode=safe_mode,
        )
        if not risk.allowed:
            self.ledger.record_risk_event(
                event_type="order_blocked",
                severity="high" if risk.safe_mode else "medium",
                action_taken="reject_order",
                details={"reasons": risk.reasons, "intent": asdict(intent)},
            )
            return {
                "accepted": False,
                "reasons": risk.reasons,
                "safe_mode": risk.safe_mode,
            }

        client_order_id = self._client_order_id(intent)
        if self._duplicate_intent(client_order_id):
            return {
                "accepted": False,
                "reasons": ["duplicate_intent"],
                "safe_mode": risk.safe_mode,
            }

        age = (
            datetime.now(tz=timezone.utc).timestamp()
            - datetime.fromisoformat(intent.timestamp).timestamp()
        )
        if age > self.settings.stale_market_data_seconds:
            return {
                "accepted": False,
                "reasons": ["stale_market_data"],
                "safe_mode": risk.safe_mode,
            }

        if (
            not self.settings.allow_after_hours
            and not self.broker.is_market_open()
        ):
            self.ledger.record_risk_event(
                event_type="order_blocked",
                severity="medium",
                action_taken="market_closed",
                details={"intent": asdict(intent)},
            )
            return {
                "accepted": False,
                "reasons": ["market_closed"],
                "safe_mode": risk.safe_mode,
            }

        order_req = {
            "symbol": intent.symbol,
            "qty": intent.qty,
            "side": intent.side,
            "type": "limit",
            "time_in_force": "day",
            "limit_price": float(intent.metadata.get("limit_price", "0") or 0),
            "client_order_id": client_order_id,
        }

        retries = 2
        last_err = None
        for _ in range(retries + 1):
            try:
                order = self.broker.submit_order(order_req)
                self.ledger.record_order(
                    {
                        "order_id": order.order_id,
                        "client_order_id": order.client_order_id,
                        "symbol": order.symbol,
                        "side": order.side,
                        "qty": order.qty,
                        "type": order.type,
                        "limit_price": order.limit_price,
                        "status": order.status,
                        "submitted_at": order.submitted_at,
                        "filled_at": order.filled_at,
                    }
                )
                return {
                    "accepted": True,
                    "order_id": order.order_id,
                    "client_order_id": order.client_order_id,
                    "safe_mode": risk.safe_mode,
                }
            except RuntimeError as exc:
                last_err = str(exc)
                time.sleep(0.5)

        self.ledger.record_risk_event(
            event_type="execution_error",
            severity="high",
            action_taken="retry_exhausted",
            details={
                "error": last_err,
                "intent": asdict(intent),
                "timestamp": _utc_iso(),
            },
        )
        return {
            "accepted": False,
            "reasons": ["execution_retry_exhausted", str(last_err)],
            "safe_mode": True,
        }
