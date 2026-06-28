"""Alpaca paper broker client wrappers and normalized DTO models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.config import Settings

try:
    from alpaca.trading.client import TradingClient
    from alpaca.trading.requests import ReplaceOrderRequest
except ImportError:  # pragma: no cover
    TradingClient = None
    ReplaceOrderRequest = None


@dataclass(frozen=True)
class BrokerAccount:
    """Normalized account snapshot returned by broker client."""

    status: str
    equity: float
    buying_power: float
    day_pnl: float
    connected: bool


@dataclass(frozen=True)
class BrokerOrder:
    """Normalized broker order view used by execution components."""

    order_id: str
    client_order_id: str
    symbol: str
    side: str
    qty: float
    status: str
    type: str
    limit_price: float | None
    submitted_at: str
    filled_at: str | None = None


class PaperAlpacaClient:
    """Thin wrapper around Alpaca client with paper-mode safeguards."""

    def __init__(self, settings: Settings) -> None:
        """Initialize Alpaca trading client in paper mode only."""
        if "paper" not in settings.alpaca_base_url.lower():
            raise RuntimeError(
                "Refusing to initialize non-paper Alpaca endpoint"
            )

        self.settings = settings
        self._client = None
        has_keys = settings.alpaca_api_key and settings.alpaca_secret_key
        if TradingClient is not None and has_keys:
            self._client = TradingClient(
                api_key=settings.alpaca_api_key,
                secret_key=settings.alpaca_secret_key,
                paper=True,
            )

    def healthy(self) -> bool:
        """Return broker connectivity health."""
        if self._client is None:
            return True
        try:
            _ = self._client.get_account()
            return True
        except (ConnectionError, RuntimeError, ValueError, TypeError):
            return False

    def get_account(self) -> BrokerAccount:
        """Return normalized account information."""
        if self._client is None:
            return BrokerAccount(
                status="ACTIVE",
                equity=100000.0,
                buying_power=100000.0,
                day_pnl=0.0,
                connected=True,
            )
        acct = self._client.get_account()
        return BrokerAccount(
            status=str(acct.status),
            equity=float(acct.equity),
            buying_power=float(acct.buying_power),
            day_pnl=float(acct.equity) - float(acct.last_equity),
            connected=True,
        )

    def list_positions(self) -> list[dict[str, Any]]:
        """Return normalized position rows from broker."""
        if self._client is None:
            return []
        positions = self._client.get_all_positions()
        out: list[dict[str, Any]] = []
        for p in positions:
            out.append(
                {
                    "symbol": str(p.symbol),
                    "qty": float(p.qty),
                    "avg_price": float(p.avg_entry_price),
                    "market_value": float(p.market_value),
                    "unrealized_pnl": float(p.unrealized_pl),
                }
            )
        return out

    def submit_order(self, order_req: Any) -> BrokerOrder:
        """Submit a new order and return normalized order details."""
        if self._client is None:
            now = datetime.now(tz=timezone.utc).isoformat()
            return BrokerOrder(
                order_id=f"mock-{order_req['client_order_id']}",
                client_order_id=order_req["client_order_id"],
                symbol=order_req["symbol"],
                side=order_req["side"],
                qty=float(order_req["qty"]),
                status="new",
                type=order_req.get("type", "limit"),
                limit_price=order_req.get("limit_price"),
                submitted_at=now,
            )

        order = self._client.submit_order(order_data=order_req)
        return BrokerOrder(
            order_id=str(order.id),
            client_order_id=str(order.client_order_id),
            symbol=str(order.symbol),
            side=str(order.side),
            qty=float(order.qty),
            status=str(order.status),
            type=str(order.order_type),
            limit_price=(
                float(order.limit_price)
                if order.limit_price
                else None
            ),
            submitted_at=str(order.submitted_at),
            filled_at=str(order.filled_at) if order.filled_at else None,
        )

    def replace_order(
        self,
        order_id: str,
        qty: float | None = None,
        limit_price: float | None = None,
    ) -> None:
        """Replace order parameters for an existing broker order."""
        if self._client is None:
            return
        if ReplaceOrderRequest is None:
            raise RuntimeError("alpaca-py ReplaceOrderRequest unavailable")
        req = ReplaceOrderRequest(qty=qty, limit_price=limit_price)
        self._client.replace_order_by_id(order_id=order_id, order_data=req)

    def cancel_order(self, order_id: str) -> None:
        """Cancel a broker order by id."""
        if self._client is None:
            return
        self._client.cancel_order_by_id(order_id)

    def list_open_orders(self) -> list[dict[str, Any]]:
        """Return normalized open-order rows from broker."""
        if self._client is None:
            return []
        orders = self._client.get_orders()
        out: list[dict[str, Any]] = []
        for o in orders:
            out.append(
                {
                    "order_id": str(o.id),
                    "client_order_id": str(o.client_order_id),
                    "symbol": str(o.symbol),
                    "side": str(o.side),
                    "qty": float(o.qty),
                    "status": str(o.status),
                    "type": str(o.order_type),
                    "limit_price": (
                        float(o.limit_price)
                        if o.limit_price
                        else None
                    ),
                    "submitted_at": str(o.submitted_at),
                    "filled_at": str(o.filled_at) if o.filled_at else None,
                }
            )
        return out
