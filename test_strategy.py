import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from trading_bot.backtester.historical_data import HistoricalDataLoader
from trading_bot.backtester.execution_simulator import (
    ExecutionSimulator, TradeRecord, TradeStatus, OrderType,
    SequencingRule, SpreadConfig, SlippageConfig, PositionSizingConfig,
    TrailingStopConfig, Instrument
)
from trading_bot.strategy.market_structure import (
    MarketStructure, find_swing_points, determine_trend_direction,
    detect_consolidation, get_market_structure, TrendDirection
)
from trading_bot.strategy.zone_detection import (
    ZoneDetectionResult, SupplyDemandZone, ZoneType, ZoneDirection,
    ZoneStatus, ZoneProximity, ZoneBaseInfo, ZoneDepartureInfo,
    ZoneQualityFeatures, create_zone_quality_features
)
from trading_bot.strategy.zone_quality import (
    ZoneQualityEngine
)
from trading_bot.strategy.fvg import detect_fvgs_from_candles, FVGDirection

print('All imports OK')

# Test with XAUUSD M15 data - use absolute path
data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'historical_data')
loader = HistoricalDataLoader(data_dir=data_dir)
data = loader.load_instrument_data('XAUUSD', 'M15', 'XAUUSD_M15.csv')
print(f'XAUUSD M15: {len(data.candles)} candles')
print(f'First: {data.candles[0].timestamp}, Last: {data.candles[-1].timestamp}')

# Test market structure analysis
highs = [c.high for c in data.candles]
lows = [c.low for c in data.candles]
closes = [c.close for c in data.candles]

ms = get_market_structure(highs, lows, swing_lookback=5, consolidation_threshold=3.0)
print(f'Market structure: direction={ms.direction.name}, consolidation={ms.consolidation}')

# Test swing point detection
swing_points = find_swing_points(highs, lows, lookback=5)
swing_highs = [sp for sp in swing_points if sp.swing_type.name == 'SWING_HIGH']
swing_lows = [sp for sp in swing_points if sp.swing_type.name == 'SWING_LOW']
print(f'Swing highs: {len(swing_highs)}, Swing lows: {len(swing_lows)}')

# Test FVG detection
fvgs = detect_fvgs_from_candles(highs, lows, closes)
print(f'FVGs detected: {len(fvgs)}')

# Test zone quality with a mock zone
if len(swing_highs) >= 2 and len(swing_lows) >= 2:
    sh = swing_highs[0]
    sl = swing_lows[0]
    zone = SupplyDemandZone(
        zone_id='test_zone',
        symbol='XAUUSD',
        timeframe='M15',
        zone_type=ZoneType.PEAK_VALLEY,
        zone_direction=ZoneDirection.SUPPLY if sh.price > sl.price else ZoneDirection.DEMAND,
        base_info=ZoneBaseInfo(base_start=0, base_end=5, base_candles=5, base_candle_count=5, base_range=abs(sh.price - sl.price)),
        proximal=sh.price if sh.price > sl.price else sl.price,
        distal=sl.price if sh.price > sl.price else sh.price,
        proximity=ZoneProximity(proximal_price=0.0, distal_price=0.0, proximal_is_above=False),
        freshness=1,
        previous_test_count=0,
        status=ZoneStatus.FRESH,
        created_timestamp=0,
        invalidated_timestamp=None,
        last_departure=ZoneDepartureInfo(strength='normal', departure_pct=0.5, atr_multiplier=1.0, classification='normal'),
        last_departure_timestamp=None,
        fvg_present=len(fvgs) > 0,
        ob_present=False,
        trend_alignment=TrendDirection.NEUTRAL,
        base_candle_count_1=0,
        base_candle_count_2_4=0,
        is_doji_base=False,
        departure_strength='normal',
        atr_at_creation=0.0,
        htf_trend=TrendDirection.NEUTRAL,
        previous_zone_reaction=False,
    )
    print(f'Zone created: {zone.zone_id}, direction={zone.zone_direction.name}')
    
    # Test zone quality
    zqe = ZoneQualityEngine()
    features = zqe.extract_features(zone, ms, data.candles[10].close if len(data.candles) > 10 else 100.0)
    score = zqe.compute_score(features)
    print(f'Zone quality: tier={score.tier}, score={score.total_score:.1f}')
else:
    print('Not enough swing points for zone detection test')

print('\nStrategy modules working correctly!')