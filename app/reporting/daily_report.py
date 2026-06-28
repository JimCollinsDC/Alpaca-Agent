"""Daily reporting helpers for markdown runbook output."""

from __future__ import annotations

from datetime import datetime, timezone

from app.state.ledger import Ledger


def generate_daily_report(ledger: Ledger) -> str:
    """Render markdown summary from ledger state snapshots."""
    positions = ledger.fetch_positions()
    open_orders = ledger.fetch_open_orders()
    risk_events = ledger.fetch_recent_risk_events(limit=50)
    policy = ledger.latest_policy() or {}

    gross = sum(abs(float(p["market_value"])) for p in positions)
    upnl = sum(float(p["unrealized_pnl"]) for p in positions)

    lines = [
        "# Daily Trading Report",
        "",
        f"Generated (UTC): {datetime.now(tz=timezone.utc).isoformat()}",
        "",
        "## Portfolio Summary",
        f"- Open positions: {len(positions)}",
        f"- Gross exposure: {gross:.2f}",
        f"- Unrealized PnL: {upnl:.2f}",
        f"- Open orders: {len(open_orders)}",
        "",
        "## Risk Events",
        f"- Last 50 events: {len(risk_events)}",
    ]

    for evt in risk_events[:10]:
        line = (
            f"- {evt['timestamp']} | {evt['event_type']} | "
            f"{evt['severity']} | {evt['action_taken']}"
        )
        lines.append(line)

    lines.extend(
        [
            "",
            "## Policy",
            f"- Active version: {policy.get('version_id', 'unknown')}",
            f"- Approval state: {policy.get('approval_state', 'unknown')}",
            f"- Metrics: {policy.get('metrics', {})}",
            "",
            "## Notes",
            "- All order intents include rationale/confidence metadata.",
            "- Hard limits and kill switch are deterministic and enforced.",
        ]
    )
    return "\n".join(lines)


def policy_evaluation_template() -> str:
    """Return a markdown template for policy review decisions."""
    return """# Policy Evaluation Template

## Candidate Metadata
- version_id:
- parent_version:
- evaluation_window:

## Quantitative Gates
- OOS Sharpe:
- Max Drawdown:
- Bootstrap Significance:
- Turnover:
- Cost Leakage (bps):
- Regime Stability:

## Replay/OOS Results
- Replay pass/fail:
- OOS pass/fail:
- Significant alpha evidence:

## Decision
- Promote / Reject:
- Reviewer:
- Timestamp (UTC):
"""
