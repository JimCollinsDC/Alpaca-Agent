"""FastAPI control-plane routes for the trading runtime."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from app.main import Runtime


def create_api(runtime: Runtime) -> FastAPI:
    """Build and return the API app bound to a runtime instance."""
    app = FastAPI(title="SPX 0DTE Paper Agent")

    @app.get("/status")
    def status() -> dict:
        return runtime.status()

    @app.get("/health")
    def health() -> dict:
        return {"ok": runtime.broker.healthy(), "safe_mode": runtime.safe_mode}

    @app.get("/metrics")
    def metrics() -> dict:
        return runtime.metrics()

    @app.post("/kill-switch/on")
    def kill_switch_on() -> dict:
        runtime.set_kill_switch(True)
        return {"kill_switch": True}

    @app.post("/kill-switch/off")
    def kill_switch_off() -> dict:
        runtime.set_kill_switch(False)
        return {"kill_switch": False}

    @app.get("/policy/current")
    def current_policy() -> dict:
        return {
            "policy": runtime.registry.current_policy(),
            "active": runtime.registry.current_policy_id(),
        }

    @app.get("/orders/open")
    def open_orders() -> dict:
        return {"open_orders": runtime.ledger.fetch_open_orders()}

    @app.get("/positions")
    def positions() -> dict:
        return {"positions": runtime.ledger.fetch_positions()}

    @app.get("/risk/breaches")
    def risk_breaches() -> dict:
        return {"events": runtime.ledger.fetch_recent_risk_events(limit=100)}

    @app.post("/run-once")
    def run_once() -> dict:
        try:
            return runtime.run_once()
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    return app
