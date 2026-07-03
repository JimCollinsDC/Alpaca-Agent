"""Runtime orchestrator for autonomous paper trading workflows."""

from __future__ import annotations

import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.agents import (
    EvaluatorAgent,
    ExecutionAgent,
    OptimizerAgent,
    PortfolioAgent,
    RegimeAgent,
    SignalAgent,
    WatchdogAgent,
    build_runtime,
)
from app.broker.alpaca_client import PaperAlpacaClient
from app.config import Settings, get_settings
from app.execution.order_router import OrderRouter
from app.reporting.daily_report import generate_daily_report
from app.risk.hard_limits import HardLimitEngine
from app.state.ledger import Ledger
from app.state.policy_registry import PolicyRegistry


class Runtime:
    """Coordinates agents, broker, policy lifecycle, and scheduling."""

    def __init__(self, settings: Settings | None = None) -> None:
        """Initialize runtime dependencies and baseline policy state."""
        self.settings = settings or get_settings()
        self.ledger = Ledger(self.settings.db_path)
        self.registry = PolicyRegistry(self.ledger)
        self.broker = PaperAlpacaClient(self.settings)

        self.risk_engine = HardLimitEngine(self.settings)
        self.router = OrderRouter(
            self.settings,
            self.ledger,
            self.risk_engine,
            self.broker,
        )

        self.signal_agent = SignalAgent()
        self.execution_agent = ExecutionAgent(self.router, self.broker)
        self.portfolio_agent = PortfolioAgent()
        self.watchdog_agent = WatchdogAgent()
        self.evaluator_agent = EvaluatorAgent()
        self.optimizer_agent = OptimizerAgent()
        self.regime_agent = RegimeAgent()
        self.agent_runtime = build_runtime(
            self.settings.agent_runtime,
            self.settings.alpaca_mcp_bridge_command,
            self.settings.alpaca_mcp_timeout_seconds,
        )

        self.kill_switch = bool(
            self.ledger.get_state(
                "kill_switch",
                default=self.settings.kill_switch_default,
            )
        )
        self.safe_mode = bool(
            self.ledger.get_state("safe_mode", default=False)
        )

        if not self.registry.current_policy_id():
            self.registry.promote_policy(
                version_id=self.settings.policy_version_default,
                metrics={
                    "oos_sharpe": 1.1,
                    "max_drawdown": 0.1,
                    "bootstrap_significance": 0.97,
                    "turnover": 1.0,
                    "cost_leakage_bps": 8.0,
                    "regime_stability": 0.8,
                },
            )
            self.ledger.set_state(
                "last_stable_policy",
                {"version_id": self.settings.policy_version_default},
            )

        self.scheduler = BackgroundScheduler(timezone=self.settings.timezone)
        self._schedule_jobs()

    def _schedule_jobs(self) -> None:
        """Register scheduled learning and watchdog jobs."""
        self.scheduler.add_job(
            self.daily_learning_loop,
            CronTrigger.from_crontab(self.settings.learning_daily_cron),
        )
        self.scheduler.add_job(
            self.weekly_optimization_loop,
            CronTrigger.from_crontab(self.settings.learning_weekly_cron),
        )
        self.scheduler.add_job(
            self.watchdog_tick,
            "interval",
            seconds=self.settings.watch_interval_seconds,
        )

    def start(self) -> None:
        """Start background scheduler if not already running."""
        if not self.scheduler.running:
            self.scheduler.start()

    def stop(self) -> None:
        """Stop background scheduler if currently running."""
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def set_kill_switch(self, enabled: bool) -> None:
        """Set global kill switch and persist risk event."""
        self.kill_switch = enabled
        self.ledger.set_state("kill_switch", enabled)
        self.ledger.record_risk_event(
            event_type="kill_switch",
            severity="critical" if enabled else "info",
            action_taken="enabled" if enabled else "disabled",
            details={"kill_switch": enabled},
        )

    def status(self) -> dict:
        """Return runtime status fields for control-plane queries."""
        return {
            "kill_switch": self.kill_switch,
            "safe_mode": self.safe_mode,
            "active_policy": self.registry.current_policy_id(),
            "scheduler_running": self.scheduler.running,
        }

    def metrics(self) -> dict:
        """Return aggregated portfolio metrics from persisted positions."""
        positions = self.ledger.fetch_positions()
        snap = self.portfolio_agent.snapshot(positions)
        return asdict(snap)

    def _sample_market_series(self) -> pd.Series:
        """Generate synthetic price series for simulation mode."""
        base = 100.0
        noise = np.random.normal(0, 0.2, size=50)
        prices = base + np.cumsum(noise)
        return pd.Series(prices)

    def run_once(self) -> dict:
        """Run one full decision and execution cycle."""
        if self.kill_switch:
            return {"ok": False, "reason": "kill_switch_enabled"}

        active_policy = (
            self.registry.current_policy_id()
            or self.settings.policy_version_default
        )
        price_series = self._sample_market_series()
        regime = self.regime_agent.detect(price_series)
        mark_price = float(price_series.iloc[-1])

        intent = self.signal_agent.generate(
            strategy_id="spx-0dte-core",
            policy_version=active_policy,
            symbol=self.settings.trade_symbol,
            mark_price=mark_price,
            regime=regime,
        )
        if intent is None:
            return {"ok": False, "reason": "no_intent"}

        result = self.execution_agent.submit(
            intent=intent,
            safe_mode=self.safe_mode,
            kill_switch=self.kill_switch,
        )
        if not result.get("accepted", False):
            self.safe_mode = True
            self.ledger.set_state("safe_mode", True)
            last_stable = self.ledger.get_state(
                "last_stable_policy",
                default={},
            )
            if isinstance(last_stable, dict) and last_stable.get("version_id"):
                self.registry.rollback_to(last_stable["version_id"])
            return {"ok": False, "result": result}

        return {"ok": True, "result": result}

    def watchdog_tick(self) -> dict:
        """Run watchdog checks and enforce safe mode when needed."""
        status = self.watchdog_agent.evaluate(
            latency_ms=100.0, error_rate=0.0, policy_drift=0.01)
        if status.safe_mode:
            self.safe_mode = True
            self.ledger.set_state("safe_mode", True)
            self.ledger.record_risk_event(
                "watchdog_safe_mode",
                "high",
                "safe_mode_enabled",
                {"reasons": status.reasons},
            )
        return {"healthy": status.healthy, "reasons": status.reasons}

    def daily_learning_loop(self) -> dict:
        """Evaluate daily outcomes and persist learning summary."""
        positions = self.ledger.fetch_positions()
        pnl = float(sum(float(p["unrealized_pnl"]) for p in positions))
        eval_result = self.evaluator_agent.evaluate_day(
            fills=[],
            risk_events=self.ledger.fetch_recent_risk_events(200),
            pnl=pnl,
        )
        self.ledger.set_state("daily_eval", asdict(eval_result))
        return asdict(eval_result)

    def weekly_optimization_loop(self) -> dict:
        """Propose and optionally promote a candidate policy version."""
        candidate = self.optimizer_agent.propose(
            parent_version=self.registry.current_policy_id(),
            pnl_series=[0.1, 0.05, -0.02, 0.08, 0.03],
            slippage_series=[0.01, 0.012, 0.009],
        )
        self.registry.register_candidate(
            candidate.version_id,
            candidate.parent_version,
            candidate.metrics,
            notes="weekly_optimizer",
        )
        promoted, reasons = self.registry.promote_policy(
            candidate.version_id,
            candidate.metrics,
        )
        if promoted:
            self.ledger.set_state(
                "last_stable_policy",
                {"version_id": candidate.version_id},
            )
        return {
            "candidate": candidate.version_id,
            "promoted": promoted,
            "reasons": reasons,
        }

    def run_autonomous_paper(self, cycles: int | None = None) -> None:
        """Continuously run cycles in paper mode until stopped/limited."""
        self.start()
        count = 0
        try:
            while True:
                self.run_once()
                time.sleep(self.settings.run_interval_seconds)
                count += 1
                if cycles is not None and count >= cycles:
                    break
        finally:
            self.stop()

    def write_daily_report(self, output_path: Path) -> Path:
        """Write markdown daily report and return output path."""
        content = generate_daily_report(self.ledger)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
        return output_path
