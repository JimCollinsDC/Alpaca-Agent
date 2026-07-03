# SPX 0DTE Autonomous Paper Trading Agent (Alpaca)

Production-grade starter project for autonomous SPX 0DTE options paper trading where AI agents can place orders directly in Alpaca paper mode, constrained by deterministic hard risk limits and full auditability.

## Safety First (Non-Negotiable)

1. Paper account only. Runtime refuses non-paper Alpaca endpoints.
2. Global kill switch halts new orders immediately.
3. Hard daily loss, max gross exposure, and max positions enforced pre-trade.
4. Any risk breach forces safe mode (reduce-only).
5. Every decision is persisted with rationale, confidence, policy version, and event details.

## Stack

- Python 3.11+
- alpaca-py
- FastAPI
- APScheduler
- pydantic + pydantic-settings
- sqlite
- pandas + numpy
- pytest

## Architecture

### Agent Execution Plane

- Signal agent: creates candidate intents.
- Risk agent: hard-constraint validation.
- Execution agent: submit/replace/cancel via order router.
- Portfolio agent: exposure and PnL snapshots.
- Watchdog agent: health and policy drift checks.

### Learning Plane

- Evaluator agent: scores realized outcomes and quality.
- Optimizer agent: proposes candidate policy updates.
- Regime agent: detects market state and stability.

### Governance Plane

- Policy registry with versioning and quantitative gates.
- Guardrails are immutable at runtime for live intents.
- Automatic rollback to last stable policy when breaches occur.

## Project Structure

- app/config.py
- app/agents/
- app/broker/alpaca_client.py
- app/risk/hard_limits.py
- app/execution/order_router.py
- app/execution/reconciliation.py
- app/state/ledger.py
- app/state/policy_registry.py
- app/reporting/daily_report.py
- app/api.py
- app/main.py
- app/cli.py
- app/server.py
- templates/
- tests/

## Setup

1. Create venv and install:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
```

1. Create env file:

```powershell
Copy-Item .env.example .env
```

1. Confirm paper-only endpoint in .env:

```text
ALPACA_BASE_URL=https://paper-api.alpaca.markets
```

## How To Use

### 1. Validate setup

```powershell
.\.venv\Scripts\python -m pytest -q
```

### 2. Start API control plane

```powershell
uvicorn app.server:app --host 0.0.0.0 --port 8000
```

### 3. Run one controlled cycle

```powershell
run-once
```

By default, new orders are blocked when the market is closed and return
`market_closed`. To allow after-hours submission, set:

```text
ALLOW_AFTER_HOURS=true
```

### 4. Run dry mode with kill switch on

```powershell
dry-run
```

### 5. Start autonomous paper run

```powershell
run-autonomous-paper --cycles 100
```

### 6. Observe runtime status

- GET /status
- GET /health
- GET /metrics
- GET /policy/current
- GET /orders/open
- GET /positions
- GET /risk/breaches

### 7. Use emergency controls if needed

- POST /kill-switch/on
- POST /kill-switch/off

## Hermes / OpenClaw / Alpaca MCP Runtime Instructions

This project ships with a runtime adapter in app/agents/runtime_adapter.py. It provides local, Hermes, OpenClaw, and `alpaca_mcp` runtime modes.

### Select runtime

Set in .env:

```text
AGENT_RUNTIME=local
```

or

```text
AGENT_RUNTIME=hermes
```

or

```text
AGENT_RUNTIME=openclaw
```

or

```text
AGENT_RUNTIME=alpaca_mcp
```

Equivalent shell override:

```powershell
$env:AGENT_RUNTIME = "hermes"
```

### Current behavior

- local: default runtime used by the orchestrator.
- hermes: adapter object is selected and can be wired to a Hermes endpoint.
- openclaw: adapter object is selected and can be wired to an OpenClaw endpoint.
- alpaca_mcp: runtime executes a local bridge command that reads JSON from stdin and returns JSON to stdout.

## Alpaca MCP (Repo-Scoped)

This repository includes workspace-scoped MCP server config in .vscode/mcp.json.

### 1. MCP server config

- File: .vscode/mcp.json
- Server name: `alpaca`
- Launch: `uvx alpaca-mcp-server`
- Credentials: loaded from environment variables (no hardcoded secrets)

### 2. Environment variables

Set these in `.env`:

```text
ALPACA_API_KEY=YOUR_PAPER_API_KEY
ALPACA_SECRET_KEY=YOUR_PAPER_SECRET_KEY
ALPACA_BASE_URL=https://paper-api.alpaca.markets
AGENT_RUNTIME=alpaca_mcp
ALPACA_MCP_BRIDGE_COMMAND=.\.venv\Scripts\python scripts\alpaca_mcp_bridge.py
ALPACA_MCP_TIMEOUT_SECONDS=20
```

### 3. Bridge contract

The `alpaca_mcp` runtime mode calls `ALPACA_MCP_BRIDGE_COMMAND` with:

- stdin: JSON payload
- stdout: JSON response

Reference bridge script included:

- scripts/alpaca_mcp_bridge.py

Replace `handle_payload(...)` in that script with your real MCP tool orchestration logic.

### 4. Verify MCP wiring

1. Run tests:

```powershell
.\.venv\Scripts\python -m pytest -q
```

1. Run one cycle:

```powershell
run-once
```

1. Confirm runtime and status:

- GET /status
- GET /health

### Wire real Hermes/OpenClaw endpoints

1. Open app/agents/runtime_adapter.py.
2. Replace stub run(...) return payloads in HermesRuntime and OpenClawRuntime with actual client calls.
3. Add any required credentials/URLs in .env and app/config.py.
4. Keep risk checks and order routing unchanged so hard limits remain deterministic.
5. Run tests and one dry-run before autonomous cycles.

### Recommended integration pattern

1. Runtime adapter generates signal/evaluation artifacts only.
2. HardLimitEngine remains final pre-trade authority.
3. OrderRouter remains the single route for broker submission.
4. Ledger records model/runtime metadata for every intent.

## Operational Endpoints

- GET /status
- GET /health
- GET /metrics
- POST /kill-switch/on
- POST /kill-switch/off
- GET /policy/current
- GET /orders/open
- GET /positions
- GET /risk/breaches
- POST /run-once

## CLI Commands

- run-autonomous-paper
- run-once
- dry-run
- replay-day
- evaluate-policy
- promote-policy
- rollback-policy
- report-daily

## Learning and Self-Improvement

- Daily reinforcement loop: PnL, slippage, and risk events.
- Weekly optimization: candidate policy with quantitative gates.
- Promotion only when gates pass.
- Auto-demotion hook and rollback to stable policy.
- Policy regret tracking and attribution hooks are persisted in ledger state.

## Emergency Procedures

1. Stop new entries immediately:
   - POST /kill-switch/on
2. Force safe mode verification:
   - GET /status and check safe_mode=true
3. Cancel stale orders:
   - Use execution agent cancel path for open orders
4. Rollback policy:
   - rollback-policy <version_id>
5. Generate forensic report:
   - report-daily --output reports/emergency_report.md

## Testing

```powershell
.\.venv\Scripts\python -m pytest -q
```

Coverage targets include:

- hard limit unit checks
- mocked broker integration and failure injection
- end-to-end day simulation
- kill switch and safe mode behavior
- policy promotion and rollback regressions

## Notes

- This repository is paper-only by design.
- Do not provide or load live trading credentials.
- For production hardening, add signed policy artifacts, immutable object storage for logs, and out-of-process risk controls.
