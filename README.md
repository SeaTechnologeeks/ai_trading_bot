# AI Trading Bot

A Python-based, safety-first trading research and backtesting project for Forex and CFD markets. It implements supply-and-demand zone detection, market structure analysis, entry confirmation, risk controls, historical backtesting, and a read-only FastAPI/MetaTrader 5 interface.

> **Safety status:** the project defaults to `DEMO` mode with `TRADING_ENABLED=false`. Live order execution is disabled in the current architecture. The MT5 integration is read-only and must not be used to bypass the risk controls or place real orders.

## What the project does

- Detects market structure, swing points, supply/demand zones, fair value gaps, and order blocks.
- Generates trade-plan and entry-confirmation signals from historical or live market data.
- Separates strategy, zone quality, market data, risk, trade management, and backtesting responsibilities.
- Supports CSV-based historical data and multi-timeframe alignment for backtesting.
- Provides walk-forward, comparison, execution-simulation, performance, and validation utilities.
- Includes deterministic demo and paper-broker implementations for simulated trading.
- Exposes a FastAPI service for health, account, market, position, and risk-status information.
- Keeps every real-trading path behind explicit configuration and the risk engine.

## Main components

| Path | Purpose |
|---|---|
| `src/trading_bot/strategy/` | Market structure, zones, FVG, order blocks, entry confirmation, and trade plans |
| `src/trading_bot/backtester/` | Historical loaders, orchestration, walk-forward testing, execution simulation, and results |
| `src/trading_bot/risk_controls.py` | Trading-enabled, position-size, and daily-loss safety checks |
| `src/trading_bot/broker.py` | Demo, paper, and MT5 broker abstractions |
| `src/trading_bot/mt5/client.py` | Read-only MetaTrader 5 market-data and account connector |
| `src/trading_bot/api/` | FastAPI application and REST routes |
| `src/historical_data/` | Included EUR/USD, GBP/USD, EUR/JPY, GBP/JPY, and XAU/USD CSV data |
| `tests/` | Strategy, backtester, data-loader, broker, and risk tests |
| `STRATEGY_SPEC.md` | Strategy requirements, architecture rules, and unresolved design decisions |

## Requirements

- Windows 10/11 for the optional MetaTrader 5 integration
- Python 3.12 or later
- Git
- MetaTrader 5 Terminal (optional; required only for live market/account reads)
- An MT5 demo account is recommended for all account testing

The core code may also run on other platforms, but MetaTrader 5 Python support is Windows-oriented.

## Local setup

### 1. Clone the repository

```powershell
git clone https://github.com/CALVINSEABALA/ai_trading_bot.git
cd ai_trading_bot
```

### 2. Create a virtual environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

If PowerShell blocks script activation, allow it for the current session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 3. Install the project

```powershell
python -m pip install -e .
python -m pip install pytest pytest-cov numpy pandas MetaTrader5
```

`MetaTrader5` is optional for CSV, backtesting, strategy, and demo-only workflows. Install it only if you intend to use the MT5 connector.

### 4. Configure environment variables

Start with the example configuration:

```powershell
Copy-Item .env.example .env
```

The safest defaults are:

```dotenv
TRADING_MODE=DEMO
TRADING_ENABLED=false
MAX_DAILY_LOSS=1000.0
MAX_POSITION_SIZE=100.0
RISK_ENGINE_ENABLED=true
```

Do not put credentials in source control. MT5 credentials can be supplied through environment variables when needed:

```dotenv
MT5_LOGIN=your_demo_login
MT5_PASSWORD=your_demo_password
MT5_SERVER=your_broker_server
```

Before starting, set environment variables in PowerShell or replace the values in your shell's process environment:

```powershell
$env:TRADING_MODE='DEMO'
$env:TRADING_ENABLED='false'
$env:RISK_ENGINE_ENABLED='true'
```

Keep `TRADING_MODE=DEMO` and `TRADING_ENABLED=false` unless you are deliberately changing a fully reviewed and tested implementation.

## Running the demo CLI

Run the demo risk check:

```powershell
python -m trading_bot.cli_demo --check
```

Display configured risk limits:

```powershell
python -m trading_bot.cli_demo --risk-limits
```

Test the demo trade gate:

```powershell
python -m trading_bot.cli_demo --simulate BUY 10 EURUSD 1.1000
```

All trade operations in demo mode should be rejected by the risk engine.

## Running the API

From the project root:

```powershell
$env:PYTHONPATH='src'
uvicorn trading_bot.api.app:app --reload --host 127.0.0.1 --port 8000
```

Open:

- API root: http://127.0.0.1:8000/
- Health: http://127.0.0.1:8000/health
- Swagger UI: http://127.0.0.1:8000/api/v1/docs
- ReDoc: http://127.0.0.1:8000/api/v1/redoc

The API attempts to initialize MT5 at startup, but it should fail safely and remain usable when MT5 or the terminal is unavailable.

## Running tests

Use the project test suite:

```powershell
python -m pytest tests/ -v
```

Run a focused test file:

```powershell
python -m pytest tests/test_orchestrator.py -v
python -m pytest tests/test_multi_tf_loader.py -v
```

Run with coverage if `pytest-cov` is installed:

```powershell
python -m pytest tests/ --cov=src/trading_bot --cov-report=term-missing
```

## Running backtests

The repository contains several validation and backtest runners. Use the main runnable scripts from the project root, for example:

```powershell
python run_full_backtest.py
python run_baseline_backtest.py
python run_complete_validation.py
```

Available scripts may be research or validation tools rather than a single production entry point. Review each script before running it and prefer the included CSV datasets for repeatable offline testing.

## Architecture

```text
Historical data / MT5 read-only market data
                 |
                 v
        Market structure analysis
                 |
                 v
    Supply/demand, FVG, and order blocks
                 |
                 v
      Zone quality and confluence
                 |
                 v
         Entry confirmation
                 |
                 v
          Risk engine gate
                 |
                 v
  Demo, paper, or broker interface
                 |
                 v
  Backtester / API / CLI / audit logs
```

The strategy is intentionally modular. The market-data, strategy, risk, trade-management, broker, backtesting, and orchestration responsibilities should remain separate. The existing strategy specification also documents parameters that remain undefined and must be derived from backtests rather than guessed.

## Safety and contribution rules

- Never commit `.env`, passwords, login IDs, API secrets, or trading credentials.
- Keep live trading disabled during development and testing.
- Do not place real MT5 orders or add order-execution calls to the read-only connector.
- Do not let an AI or LLM directly determine position size or override risk limits.
- Keep `MAX_DAILY_LOSS` and `MAX_POSITION_SIZE` behind the deterministic risk engine.
- Use demo mode, paper mode, and historical backtesting to validate changes.
- Read `STRATEGY_SPEC.md` before changing strategy rules or zone-quality behavior.
- Run the full test suite before pushing strategy or risk-engine changes.

## Documentation

- `STRATEGY_SPEC.md` - supply/demand strategy rules and architecture constraints
- `FINAL_VALIDATION_REPORT.md` - consolidated validation summary
- `PHASE3_FINAL_REPORT.md` - later implementation and validation report
- `PHASE_3B5_STRATEGY_COMPONENT_INTEGRATION_READINESS_AUDIT.md` - integration readiness audit

## License

No license file is currently included. Add a license before redistributing or publishing the project as open source.