"""
Backtest Configuration Module.

Holds all configuration for the backtesting pipeline.
Defines instruments, timeframes, risk parameters, and simulation settings.
All values are read-only for the backtester - strategy rules remain unchanged.

CRITICAL SAFETY: Does NOT modify strategy rules, risk controls, or STRATEGY_SPEC.md.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict, List, NamedTuple, Optional
from pathlib import Path


class BacktestConfig(NamedTuple):
    """Immutable backtest configuration.

    All values are determined at backtest initialization and cannot
    be modified during a backtest run. This ensures deterministic results.
    """

    # Instruments to test
    instruments: List[str]

    # Timeframes for the strategy sequence
    # H4 = higher-timeframe trend/context
    # H1 = top-down confirmation/context
    # M15 = entry timeframe
    timeframes: List[str]

    # Initial account equity (currency units)
    initial_equity: float

    # Risk per trade as percentage of equity
    risk_per_trade_pct: float

    # Maximum trades per day (daily rule enforcement)
    max_trades_per_day: int

    # Spread configuration
    spread_type: str  # "fixed", "symbol_specific", "points"
    spread_value: float  # Spread in points/pips

    # Slippage configuration
    slippage_type: str  # "zero", "configured", "points"
    slippage_value: float  # Slippage in points/pips

    # Sequencing rule: SL/TP hit order when both touch same candle
    sequencing_rule: str  # "sl_first", "tp_first", "concurrent"

    # Trailing stop mode
    trailing_stop_mode: str  # "disabled", "fixed", "atr", "structure"

    # Whether to enforce daily trade rules
    enforce_daily_rules: bool

    # Whether to log every setup (including rejected)
    log_all_setups: bool

    # Output directory for results
    output_dir: str

    # CSV log directory
    log_dir: str

    # Class method to create default configuration

    @classmethod
    def default_config(cls) -> "BacktestConfig":
        """Create default backtest configuration.

        Returns:
            BacktestConfig with sensible defaults for strategy validation.
        """
        return cls(
            instruments=["XAUUSD", "EURUSD", "GBPUSD", "EURJPY", "GBPJPY"],
            timeframes=["H4", "H1", "M15"],
            initial_equity=10000.0,
            risk_per_trade_pct=1.0,
            max_trades_per_day=2,
            spread_type="fixed",
            spread_value=1.5,
            slippage_type="zero",
            slippage_value=0.0,
            sequencing_rule="sl_first",
            trailing_stop_mode="disabled",
            enforce_daily_rules=True,
            log_all_setups=True,
            output_dir="backtest_results",
            log_dir="setup_logs",
        )

    # Instance methods to get derived values

    def get_spread_points(self, instrument: Instrument) -> float:
        """Get spread in points for a given instrument.

        Args:
            instrument: Instrument enum value

        Returns:
            Spread value in instrument-specific points
        """
        pip_sizes = {
            "XAUUSD": 0.1,
            "EURUSD": 0.0001,
            "GBPUSD": 0.0001,
            "EURJPY": 0.01,
            "GBPJPY": 0.01,
        }
        pip_size = pip_sizes.get(instrument, 0.0001)
        return self.spread_value * pip_size

    def get_slippage_points(self, instrument: Instrument) -> float:
        """Get slippage in points for a given instrument.

        Args:
            instrument: Instrument enum value

        Returns:
            Slippage value in instrument-specific points
        """
        pip_sizes = {
            "XAUUSD": 0.1,
            "EURUSD": 0.0001,
            "GBPUSD": 0.0001,
            "EURJPY": 0.01,
            "GBPJPY": 0.01,
        }
        pip_size = pip_sizes.get(instrument, 0.0001)
        return self.slippage_value * pip_size

    def is_instrument(self, symbol: str) -> bool:
        """Check if symbol is in the backtest instrument list.

        Args:
            symbol: Instrument symbol to check

        Returns:
            True if symbol is configured for backtesting
        """
        return symbol in self.instruments


# Instrument pip size mapping (for spread/slippage conversion)
PIP_SIZES: Dict[str, float] = {
    "XAUUSD": 0.1,    # Gold: 0.1 per pip
    "EURUSD": 0.0001, # EURUSD: 1 pip = 0.0001
    "GBPUSD": 0.0001, # GBPUSD: 1 pip = 0.0001
    "EURJPY": 0.01,   # EURJPY: 1 pip = 0.01
    "GBPJPY": 0.01,   # GBPJPY: 1 pip = 0.01
    "DEFAULT": 0.0001,  # Default FX pip size
}


# Environment overrides (read at config creation, immutable thereafter)

def apply_env_overrides(config: BacktestConfig) -> BacktestConfig:
    """Apply environment variable overrides to configuration.

    Allows overriding config values via environment variables for
    flexible backtest runs without code changes.

    Supported env vars:
    - BACKTEST_INITIAL_EQUITY
    - BACKTEST_RISK_PCT
    - BACKTEST_MAX_TRADES_PER_DAY
    - BACKTEST_SPREAD_TYPE
    - BACKTEST_SPREAD_VALUE
    - BACKTEST_SLIPPAGE_TYPE
    - BACKTEST_SLIPPAGE_VALUE
    - BACKTEST_SEQUENCING_RULE
    - BACKTEST_TRAILING_STOP_MODE
    - BACKTEST_ENFORCE_DAILY_RULES
    - BACKTEST_LOG_ALL_SETUPS
    - BACKTEST_OUTPUT_DIR
    - BACKTEST_LOG_DIR

    Args:
        config: Base configuration to override

    Returns:
        Updated configuration with env overrides applied
    """
    import os as _os

    # Mapping of env vars to config field names and conversion
    override_map: Dict[str, Any] = {
        "BACKTEST_INITIAL_EQUITY": ("initial_equity", float),
        "BACKTEST_RISK_PCT": ("risk_per_trade_pct", float),
        "BACKTEST_MAX_TRADES_PER_DAY": ("max_trades_per_day", int),
        "BACKTEST_SPREAD_TYPE": ("spread_type", str),
        "BACKTEST_SPREAD_VALUE": ("spread_value", float),
        "BACKTEST_SLIPPAGE_TYPE": ("slippage_type", str),
        "BACKTEST_SLIPPAGE_VALUE": ("slippage_value", float),
        "BACKTEST_SEQUENCING_RULE": ("sequencing_rule", str),
        "BACKTEST_TRAILING_STOP_MODE": ("trailing_stop_mode", str),
        "BACKTEST_ENFORCE_DAILY_RULES": ("enforce_daily_rules", lambda v: v.lower() == "true"),
        "BACKTEST_LOG_ALL_SETUPS": ("log_all_setups", lambda v: v.lower() == "true"),
        "BACKTEST_OUTPUT_DIR": ("output_dir", str),
        "BACKTEST_LOG_DIR": ("log_dir", str),
    }

    # Build a mutable dict from the NamedTuple
    config_dict = config._asdict()

    for env_var, (field, converter) in override_map.items():
        env_val = _os.getenv(env_var)
        if env_val is not None:
            try:
                config_dict[field] = converter(env_val)
            except (ValueError, TypeError) as e:
                print(f"Warning: Failed to override {env_var}='{env_val}': {e}")

    # Return new BacktestConfig with updated values
    return BacktestConfig(**config_dict)


# Backtest session tracking

class BacktestSession(NamedTuple):
    """Tracks a single backtest session state.

    Used for multi-run backtesting with resumption capability.
    """

    session_id: str
    started_at: datetime
    instruments_tested: List[str]
    timeframes_used: List[str]
    total_setups_detected: int
    total_trades_generated: int
    completed: bool = False
    final_metrics: Optional[Dict[str, Any]] = None

    def mark_completed(self, metrics: Dict[str, Any]) -> "BacktestSession":
        """Mark session as completed with final metrics.

        Args:
            metrics: Performance metrics dict

        Returns:
            New session marked as completed
        """
        return self._replace(
            completed=True,
            final_metrics=metrics,
        )


# Legacy compatibility: dict-based config for existing code

def config_to_dict(config: BacktestConfig) -> Dict[str, Any]:
    """Convert BacktestConfig to dict for legacy compatibility.

    Args:
        config: BacktestConfig instance

    Returns:
        Dict with all configuration values
    """
    return config._asdict()


def dict_to_config(d: Dict[str, Any]) -> BacktestConfig:
    """Convert dict to BacktestConfig for legacy compatibility.

    Args:
        d: Dict with config values

    Returns:
        BacktestConfig instance
    """
    return BacktestConfig(**d)