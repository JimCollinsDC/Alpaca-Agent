"""Minimal stdin/stdout bridge contract for `alpaca_mcp` runtime mode.

This script is intentionally simple: it proves the runtime adapter wiring by
accepting JSON payload from stdin and returning JSON to stdout. Replace the
`handle_payload` implementation with real MCP tool calls in your environment.
"""

from __future__ import annotations

import json
import sys
from typing import Any


def handle_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a basic structured response for runtime bridge verification."""
    return {
        "ok": True,
        "bridge": "alpaca_mcp_bridge.py",
        "echo": payload,
    }


def main() -> int:
    """Read JSON from stdin, process it, and emit JSON to stdout."""
    raw = sys.stdin.read().strip()
    payload: dict[str, Any] = {}
    if raw:
        payload = json.loads(raw)

    result = handle_payload(payload)
    sys.stdout.write(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
