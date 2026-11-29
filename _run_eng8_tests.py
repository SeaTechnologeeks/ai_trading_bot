"""Temporary runner: executes pytest and writes a UTF-8 report to disk."""
import io
import sys
import time

sys.path.insert(0, r"D:\Projects\trading_bot\src")

import pytest

OUT = r"D:\Projects\trading_bot\_pytest_result.txt"

buf = io.StringIO()
start = time.time()
code = pytest.main(
    [r"D:\Projects\trading_bot\tests\test_multi_tf_loader.py", "-v", "--tb=short", "-p", "no:cacheprovider"],
    plugins=[],
)
elapsed = time.time() - start
buf.write("\n\nELAPSED_SECONDS={0:.1f}\n".format(elapsed))

with open(OUT, "w", encoding="utf-8") as f:
    f.write(buf.getvalue())

with open(OUT, "a", encoding="utf-8") as f:
    pass

print("EXITCODE={0} ELAPSED={1:.1f}s REPORT={2}".format(code, elapsed, OUT))
