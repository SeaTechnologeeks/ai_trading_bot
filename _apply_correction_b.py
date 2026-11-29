"""Apply Correction B: fix test assertion wording."""
from __future__ import annotations

p = r"D:\Projects\trading_bot\tests\test_multi_tf_loader.py"
old = 'assert "identity mismatch" in str(exc.value).lower()'
new = 'assert "timeframe mismatch" in str(exc.value).lower()'

s = open(p, encoding="utf-8").read()
count = s.count(old)
print("Found {0} occurrence(s)".format(count))
assert count == 1, "expected exactly 1, found {0}".format(count)
s = s.replace(old, new)
open(p, "w", encoding="utf-8", newline="").write(s)
print("Correction B applied: identity mismatch -> timeframe mismatch")
