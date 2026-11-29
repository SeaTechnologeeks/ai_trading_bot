import sys; sys.path.insert(0, 'src')
from pathlib import Path
from trading_bot.backtester.multi_tf_loader import load_multi_timeframe_data

DATA_DIR = Path('src/historical_data')
print('Testing ENG-8 implementation...')
print('Data directory:', DATA_DIR)
print('  H4:', (DATA_DIR / 'EURUSD_H4.csv').exists())
print('  H1:', (DATA_DIR / 'EURUSD_H1.csv').exists())
print('  M15:', (DATA_DIR / 'EURUSD_M15.csv').exists())

data = load_multi_timeframe_data(
    symbol='EURUSD',
    timeframes=['H4', 'H1', 'M15'],
    csv_files={'H4': 'EURUSD_H4.csv', 'H1': 'EURUSD_H1.csv', 'M15': 'EURUSD_M15.csv'},
    data_dir=str(DATA_DIR)
)
print('Successfully loaded EURUSD data')
print('  Symbol:', data.symbol)
print('  H4 candles:', len(data.h4_candles[0].candles))
print('  H1 candles:', len(data.h1_candles[0].candles))
print('  M15 candles:', len(data.m15_candles[0].candles))
print('  Alignment mode:', data.alignment_mode)
print('ENG-8 implementation works correctly')
