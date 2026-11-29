import sys
sys.path.insert(0, 'src')
from trading_bot.backtester.historical_data import HistoricalDataLoader
import os

loader = HistoricalDataLoader(data_dir=os.path.join('src', 'historical_data'))
symbols_timeframes = [
    ('XAUUSD', 'M15'), ('XAUUSD', 'H1'), ('XAUUSD', 'H4'),
    ('EURUSD', 'M15'), ('EURUSD', 'H1'), ('EURUSD', 'H4'),
    ('GBPUSD', 'M15'), ('GBPUSD', 'H1'), ('GBPUSD', 'H4'),
    ('EURJPY', 'M15'), ('EURJPY', 'H1'), ('EURJPY', 'H4'),
    ('GBPJPY', 'M15'), ('GBPJPY', 'H1'), ('GBPJPY', 'H4'),
]
print('DATASET AUDIT')
print('Instrument | Timeframe | First timestamp | Last timestamp | Candle count')
print('-' * 80)
for symbol, tf in symbols_timeframes:
    fn = symbol + '_' + tf + '.csv'
    try:
        data = loader.load_instrument_data(symbol, tf, fn)
        first_ts = data.candles[0].timestamp.strftime('%Y-%m-%d %H:%M')
        last_ts = data.candles[-1].timestamp.strftime('%Y-%m-%d %H:%M')
        print(f'{symbol:9} | {tf:9} | {first_ts:17} | {last_ts:17} | {len(data.candles):14}')
    except Exception as e:
        print(f'{symbol:9} | {tf:9} | ERROR: {str(e):65}')