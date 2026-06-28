"""Runtime adapters for local, Hermes, and OpenClaw execution backends."""

from __future__ import annotations

from dataclasses import dataclass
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


def build_runtime(runtime_name: str) -> AgentRuntime:
    """Build a runtime adapter instance from configured runtime name."""
    key = runtime_name.lower().strip()
    if key == "hermes":
        return HermesRuntime()
    if key == "openclaw":
        return OpenClawRuntime()
    return LocalRuntime()
