"""
Backtesting Module - Complete backtesting infrastructure with execution simulation.

This module orchestrates the complete backtest lifecycle:
- Records every detected setup with complete audit trail
- Enables comparative analysis across strategy parameters
- Supports in-sample / out-of-sample / walk-forward testing
- Tracks MAE/MFE and R-multiples
- Provides deterministic historical trade simulation
- Pure logging/analysis - NO trade execution

Architecture flow (enforced):
  OpenClaw ← analysis ← Strategy Engine ← Risk Engine ← Signal ← Backtester
  All data flows downstream; backtester never feeds back into execution modules.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, NamedTuple, Optional

# Core result types
from .setup_logger import SetupLogEntry, SetupStatus
from .comparison_matrix import ComparisonMatrix, ComparisonCategory
from .walk_forward import WalkForwardIterator, WalkForwardResult
from .pv_cp_normalization import PVCPNormalization, BaseSize, NormalizedCalculation
from .execution_simulator import ExecutionSimulator, TradeRecord, TradeStatus, OrderType
from .trade_analyzer import TradeAnalyzer, PerformanceMetrics, quick_analyze

# Re-export for convenience
export_symbols = [
    "SetupLogEntry",
    "SetupStatus",
    "ComparisonMatrix",
    "ComparisonCategory",
    "WalkForwardIterator",
    "WalkForwardResult",
    "PVCPNormalization",
    "BaseSize",
    "NormalizedCalculation",
    "ExecutionSimulator",
    "TradeRecord",
    "TradeStatus",
    "OrderType",
    "TradeAnalyzer",
    "PerformanceMetrics",
    "quick_analyze",
]