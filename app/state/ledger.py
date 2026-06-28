"""SQLite-backed state/event ledger used by runtime components."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any, Iterator


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(tz=timezone.utc).isoformat()


class Ledger:
    """Persistence gateway for intents, orders, fills, and policies."""

    def __init__(self, db_path: Path) -> None:
        """Initialize ledger with database path and schema."""
        self.db_path = db_path
        self._lock = Lock()
        self._init_schema()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        """Yield a thread-safe SQLite connection with row mapping."""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            finally:
                conn.close()

    def _init_schema(self) -> None:
        """Create all required tables if they do not exist."""
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS order_intents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    strategy_id TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    qty REAL NOT NULL,
                    confidence REAL NOT NULL,
                    rationale TEXT NOT NULL,
                    policy_version TEXT NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT NOT NULL,
                    client_order_id TEXT NOT NULL UNIQUE,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    qty REAL NOT NULL,
                    type TEXT NOT NULL,
                    limit_price REAL,
                    status TEXT NOT NULL,
                    submitted_at TEXT NOT NULL,
                    filled_at TEXT
                );

                CREATE TABLE IF NOT EXISTS fills (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fill_id TEXT NOT NULL,
                    order_id TEXT NOT NULL,
                    qty REAL NOT NULL,
                    price REAL NOT NULL,
                    fee REAL NOT NULL,
                    slippage REAL NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS positions (
                    symbol TEXT PRIMARY KEY,
                    qty REAL NOT NULL,
                    avg_price REAL NOT NULL,
                    market_value REAL NOT NULL,
                    unrealized_pnl REAL NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS risk_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    action_taken TEXT NOT NULL,
                    details TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS policy_versions (
                    version_id TEXT PRIMARY KEY,
                    parent_version TEXT,
                    metrics TEXT NOT NULL,
                    approval_state TEXT NOT NULL,
                    activated_at TEXT,
                    created_at TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS system_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def _to_json(self, value: Any) -> str:
        """Serialize values to JSON, expanding dataclasses first."""
        if is_dataclass(value):
            value = asdict(value)
        return json.dumps(value, default=str)

    def set_state(self, key: str, value: Any) -> None:
        """Upsert a key/value row into system state."""
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO system_state(key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key)
                DO UPDATE SET
                    value=excluded.value,
                    updated_at=excluded.updated_at
                """,
                (key, self._to_json(value), utc_now_iso()),
            )

    def get_state(self, key: str, default: Any = None) -> Any:
        """Fetch a state value by key, returning default if absent."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT value FROM system_state WHERE key = ?",
                (key,),
            ).fetchone()
            if not row:
                return default
            return json.loads(row["value"])

    def record_order_intent(self, payload: dict[str, Any]) -> int:
        """Persist order intent payload and return row id."""
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO order_intents(
                    timestamp, agent_id, strategy_id, symbol, side, qty,
                    confidence, rationale, policy_version, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["timestamp"],
                    payload["agent_id"],
                    payload["strategy_id"],
                    payload["symbol"],
                    payload["side"],
                    payload["qty"],
                    payload["confidence"],
                    payload["rationale"],
                    payload["policy_version"],
                    self._to_json(payload.get("metadata", {})),
                ),
            )
            return int(cur.lastrowid)

    def record_order(self, payload: dict[str, Any]) -> None:
        """Persist or replace normalized order payload."""
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO orders(
                    order_id, client_order_id, symbol, side, qty,
                    type, limit_price, status, submitted_at, filled_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["order_id"],
                    payload["client_order_id"],
                    payload["symbol"],
                    payload["side"],
                    payload["qty"],
                    payload["type"],
                    payload.get("limit_price"),
                    payload["status"],
                    payload["submitted_at"],
                    payload.get("filled_at"),
                ),
            )

    def record_fill(self, payload: dict[str, Any]) -> None:
        """Persist fill payload to fill history table."""
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO fills(
                    fill_id, order_id, qty,
                    price, fee, slippage, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["fill_id"],
                    payload["order_id"],
                    payload["qty"],
                    payload["price"],
                    payload.get("fee", 0.0),
                    payload.get("slippage", 0.0),
                    payload.get("created_at", utc_now_iso()),
                ),
            )

    def upsert_position(self, payload: dict[str, Any]) -> None:
        """Insert or update a position snapshot row."""
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO positions(
                    symbol, qty, avg_price,
                    market_value, unrealized_pnl, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol)
                DO UPDATE SET
                    qty=excluded.qty,
                    avg_price=excluded.avg_price,
                    market_value=excluded.market_value,
                    unrealized_pnl=excluded.unrealized_pnl,
                    updated_at=excluded.updated_at
                """,
                (
                    payload["symbol"],
                    payload["qty"],
                    payload["avg_price"],
                    payload["market_value"],
                    payload["unrealized_pnl"],
                    payload.get("updated_at", utc_now_iso()),
                ),
            )

    def record_risk_event(
        self,
        event_type: str,
        severity: str,
        action_taken: str,
        details: dict[str, Any],
    ) -> None:
        """Persist risk event with structured details."""
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO risk_events(
                    timestamp, event_type,
                    severity, action_taken, details
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    utc_now_iso(),
                    event_type,
                    severity,
                    action_taken,
                    self._to_json(details),
                ),
            )

    def record_policy_version(
        self,
        version_id: str,
        parent_version: str | None,
        metrics: dict[str, Any],
        approval_state: str,
        activated_at: str | None,
        notes: str = "",
    ) -> None:
        """Persist policy version metadata and activation state."""
        with self._conn() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO policy_versions(
                    version_id, parent_version, metrics,
                    approval_state, activated_at, created_at, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version_id,
                    parent_version,
                    self._to_json(metrics),
                    approval_state,
                    activated_at,
                    utc_now_iso(),
                    notes,
                ),
            )

    def latest_policy(self) -> dict[str, Any] | None:
        """Return most recent policy row with parsed metrics."""
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT version_id, parent_version, metrics,
                       approval_state, activated_at, created_at, notes
                FROM policy_versions
                ORDER BY COALESCE(activated_at, created_at) DESC
                LIMIT 1
                """
            ).fetchone()
            if not row:
                return None
            out = dict(row)
            out["metrics"] = json.loads(out["metrics"])
            return out

    def fetch_open_orders(self) -> list[dict[str, Any]]:
        """Return currently open orders from ledger storage."""
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT * FROM orders
                WHERE status IN ('new', 'accepted', 'partially_filled')
                ORDER BY submitted_at DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def fetch_positions(self) -> list[dict[str, Any]]:
        """Return all persisted positions sorted by symbol."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM positions ORDER BY symbol"
            ).fetchall()
            return [dict(r) for r in rows]

    def fetch_recent_risk_events(
        self,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Return recent risk events with parsed detail objects."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM risk_events ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                item["details"] = json.loads(item["details"])
                out.append(item)
            return out
