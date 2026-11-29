import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from trading_bot.backtester.historical_data import HistoricalDataLoader, DataPoint
from trading_bot.backtester.execution_simulator import (
    ExecutionSimulator, TradeRecord, TradeStatus, OrderType,
    SequencingRule, SpreadConfig, SlippageConfig, PositionSizingConfig,
    TrailingStopConfig, Instrument
)
print('Imports OK')

# Test TradeRecord
tr = TradeRecord(setup_id='test', entry_price=1.0, sl_price=0.9, tp_price=1.1, order_type=OrderType.PENDING)
print('TradeRecord attrs:', [a for a in dir(tr) if not a.startswith('_')])
print('pnl attr:', hasattr(tr, 'pnl'))

# Test ExecutionSimulator
sim = ExecutionSimulator(
    spread_config=SpreadConfig(spread_type='fixed', fixed_value=1.5, symbol=Instrument.XAUUSD),
    slippage_config=SlippageConfig(slippage_type='zero'),
    position_sizing=PositionSizingConfig(),
    trailing_stop=TrailingStopConfig(mode='disabled'),
    instrument=Instrument.XAUUSD,
    sequencing_rule=SequencingRule.SL_FIRST
)
print('Simulator OK')

# Test simulate_setup
result = sim.simulate_setup(
    setup_id='test_setup',
    entry_price=100.0,
    sl_price=99.0,
    tp_price=102.0,
    order_type=OrderType.PENDING,
    zone_entry_price=100.0,
    candle_data=[],
    current_idx=0,
)
print('Setup result:', result.status.name if result else None)
print('Stats:', sim.get_statistics())

# Test market structure import
from trading_bot.strategy.market_structure import (
    MarketStructure, find_swing_points, determine_trend_direction,
    detect_consolidation, get_market_structure, TrendDirection
)
print('Market structure imports OK')

# Test FVG import
from trading_bot.strategy.fvg import detect_fvgs_from_candles, FVGDirection
print('FVG imports OK')