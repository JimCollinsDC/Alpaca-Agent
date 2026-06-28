"""Execution agent wrapper around order routing and broker actions."""

from __future__ import annotations

from datetime import datetime, timezone

from app.broker.alpaca_client import PaperAlpacaClient
from app.execution.order_router import OrderRouter
from app.risk.hard_limits import TradeIntent


class ExecutionAgent:
    """Submits, amends, and monitors orders through the router/broker."""

    def __init__(
        self,
        router: OrderRouter,
        broker: PaperAlpacaClient,
        agent_id: str = "execution-agent",
    ) -> None:
        """Store dependencies used for order lifecycle management."""
        self.router = router
        self.broker = broker
        self.agent_id = agent_id

    def submit(
        self,
        intent: TradeIntent,
        safe_mode: bool,
        kill_switch: bool,
    ) -> dict:
        """Submit a trade intent through guarded routing checks."""
        return self.router.submit_intent(
            intent=intent,
            safe_mode=safe_mode,
            kill_switch=kill_switch,
        )

    def replace(
        self,
        order_id: str,
        qty: float | None = None,
        limit_price: float | None = None,
    ) -> dict:
        """Replace an existing order quantity and/or limit price."""
        self.broker.replace_order(
            order_id=order_id,
            qty=qty,
            limit_price=limit_price,
        )
        return {"ok": True, "order_id": order_id}

    def cancel(self, order_id: str) -> dict:
        """Cancel an existing order at the broker."""
        self.broker.cancel_order(order_id=order_id)
        return {"ok": True, "order_id": order_id}

    def monitor_open_orders(self, timeout_seconds: int = 60) -> dict:
        """Return partial fills and timeout escalations for open orders."""
        now = datetime.now(tz=timezone.utc)
        partial_fills: list[str] = []
        timeout_escalations: list[str] = []

        for order in self.broker.list_open_orders():
            status = str(order.get("status", "")).lower()
            if status == "partially_filled":
                partial_fills.append(order["order_id"])

            submitted_at = order.get("submitted_at")
            if submitted_at:
                age = (
                    now.timestamp()
                    - datetime.fromisoformat(submitted_at).timestamp()
                )
                if age > timeout_seconds:
                    timeout_escalations.append(order["order_id"])

        return {
            "partial_fills": partial_fills,
            "timeout_escalations": timeout_escalations,
        }
