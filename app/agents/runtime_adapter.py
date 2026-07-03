"""Runtime adapters for local, Hermes, OpenClaw, and Alpaca MCP backends."""

from __future__ import annotations

from dataclasses import dataclass
import json
import shlex
import subprocess
from typing import Any, Protocol


class AgentRuntime(Protocol):
    """Protocol implemented by all runtime adapters."""

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Execute a runtime call for a payload and return response data."""
        return {"payload": payload}


@dataclass
class LocalRuntime:
    """Default local runtime that echoes payload metadata."""

    name: str = "local"

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Return payload wrapped with local runtime marker."""
        return {"runtime": self.name, "payload": payload}


@dataclass
class HermesRuntime:
    """Hermes runtime stub for future external integration."""

    endpoint: str = ""

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Return payload wrapped with Hermes runtime marker."""
        return {
            "runtime": "hermes",
            "endpoint": self.endpoint,
            "payload": payload,
        }


@dataclass
class OpenClawRuntime:
    """OpenClaw runtime stub for future external integration."""

    endpoint: str = ""

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Return payload wrapped with OpenClaw runtime marker."""
        return {
            "runtime": "openclaw",
            "endpoint": self.endpoint,
            "payload": payload,
        }


@dataclass
class AlpacaMCPRuntime:
    """Runtime that calls a local Alpaca MCP bridge command."""

    bridge_command: str = ""
    timeout_seconds: int = 20

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Execute MCP bridge command and return normalized result payload."""
        if not self.bridge_command.strip():
            return {
                "runtime": "alpaca_mcp",
                "ok": False,
                "error": "ALPACA_MCP_BRIDGE_COMMAND is not configured",
                "payload": payload,
            }

        try:
            proc = subprocess.run(
                shlex.split(self.bridge_command),
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "runtime": "alpaca_mcp",
                "ok": False,
                "error": "bridge command timed out",
                "payload": payload,
            }

        if proc.returncode != 0:
            return {
                "runtime": "alpaca_mcp",
                "ok": False,
                "error": proc.stderr.strip() or "bridge command failed",
                "payload": payload,
            }

        output = proc.stdout.strip()
        if not output:
            return {
                "runtime": "alpaca_mcp",
                "ok": True,
                "result": {},
            }

        try:
            parsed = json.loads(output)
        except json.JSONDecodeError:
            parsed = {"raw": output}

        return {
            "runtime": "alpaca_mcp",
            "ok": True,
            "result": parsed,
        }


def build_runtime(
    runtime_name: str,
    mcp_bridge_command: str = "",
    mcp_timeout_seconds: int = 20,
) -> AgentRuntime:
    """Build a runtime adapter instance from configured runtime name."""
    key = runtime_name.lower().strip()
    if key == "hermes":
        return HermesRuntime()
    if key == "openclaw":
        return OpenClawRuntime()
    if key == "alpaca_mcp":
        return AlpacaMCPRuntime(
            bridge_command=mcp_bridge_command,
            timeout_seconds=mcp_timeout_seconds,
        )
    return LocalRuntime()
