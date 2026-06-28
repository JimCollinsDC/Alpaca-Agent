"""CLI command entrypoints for runtime, policy, and reporting tasks."""

from __future__ import annotations

import argparse
from pathlib import Path

from app.main import Runtime


def run_autonomous_paper_cmd() -> None:
    """Run autonomous paper trading loop from CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Run autonomous paper trading loop",
    )
    parser.add_argument("--cycles", type=int, default=None)
    args = parser.parse_args()
    Runtime().run_autonomous_paper(cycles=args.cycles)


def run_once_cmd() -> None:
    """Run one orchestrator cycle and print the result."""
    out = Runtime().run_once()
    print(out)


def dry_run_cmd() -> None:
    """Run one cycle with kill switch forced on for dry-run behavior."""
    rt = Runtime()
    rt.set_kill_switch(True)
    out = rt.run_once()
    print({"mode": "dry-run", **out})


def replay_day_cmd() -> None:
    """Replay a fixed number of runtime cycles for simulation."""
    parser = argparse.ArgumentParser(
        description="Replay one historical day from ledger snapshots",
    )
    parser.add_argument("--cycles", type=int, default=20)
    args = parser.parse_args()
    rt = Runtime()
    for _ in range(args.cycles):
        rt.run_once()
    print({"ok": True, "replay_cycles": args.cycles})


def evaluate_policy_cmd() -> None:
    """Execute daily evaluation loop and print computed metrics."""
    rt = Runtime()
    out = rt.daily_learning_loop()
    print({"evaluation": out})


def promote_policy_cmd() -> None:
    """Run weekly optimization and print promotion outcome."""
    rt = Runtime()
    out = rt.weekly_optimization_loop()
    print(out)


def rollback_policy_cmd() -> None:
    """Rollback active policy to a requested version id."""
    parser = argparse.ArgumentParser(
        description="Rollback to an earlier policy version",
    )
    parser.add_argument("version_id", type=str)
    args = parser.parse_args()
    rt = Runtime()
    rt.registry.rollback_to(args.version_id)
    print({"rolled_back_to": args.version_id})


def report_daily_cmd() -> None:
    """Generate and write daily markdown report to output path."""
    parser = argparse.ArgumentParser(
        description="Generate daily report markdown",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="reports/daily_report.md",
    )
    args = parser.parse_args()
    rt = Runtime()
    path = rt.write_daily_report(Path(args.output))
    print({"report": str(path)})
