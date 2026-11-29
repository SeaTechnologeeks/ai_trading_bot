"""Task 8: Signal Validation Runner"""
import sys
import os
import json

project_dir = r'D:\Projects\trading_bot'
os.chdir(project_dir)
sys.path.insert(0, project_dir)

from signal_validation import HistoricalSignalValidator

print('=== TASK 8: SIGNAL VALIDATION ===')
print(f'Project: {project_dir}')
print()

validator = HistoricalSignalValidator()
result = validator.run_complete_validation()

# Save output
output_path = os.path.join(project_dir, 'signal_validation_output.json')
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(result, f, indent=2, default=str)

print('Output saved to:', output_path)
print('Output file exists:', os.path.exists(output_path))
print()
print('VALIDATION SUMMARY')
print('Total signals:', result['validation_summary']['total_signals'])
print('Verdict:', result['validation_status'])
print()
print('=== TASK 8 COMPLETE ===')