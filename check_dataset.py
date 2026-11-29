"""
Check the structure and row count of the XAUUSD_M15 dataset.
"""
import os
import sys
import pandas as pd

project_dir = r'D:\Projects\trading_bot'
sys.path.insert(0, project_dir)

data_dir = os.path.join(project_dir, 'src', 'historical_data')
data_file = os.path.join(data_dir, 'XAUUSD_M15.csv')

print(f"Data file: {data_file}")
print(f"File size: {os.path.getsize(data_file) / 1024 / 1024:.2f} MB")

if os.path.exists(data_file):
    df = pd.read_csv(data_file)
    print(f"\nRow count: {len(df)}")
    print(f"Column count: {len(df.columns)}")
    print(f"\nColumns: {list(df.columns)}")
    print(f"\nFirst 3 rows:")
    print(df.head(3))
    print(f"\nLast 3 rows:")
    print(df.tail(3))
    print(f"\nData types:")
    print(df.dtypes)
else:
    print("File not found")
