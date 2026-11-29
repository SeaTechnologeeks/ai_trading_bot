"""Phase 3B.1c: Run pytest and capture raw output for evidence."""
import sys
import subprocess
import io

result = subprocess.run(
    [r"C:\Python314\python.exe", "-m", "pytest", 
     r"D:\Projects\trading_bot\tests\test_multi_tf_loader.py", 
     "-v", "--tb=long"],
    cwd=r"D:\Projects\trading_bot",
    capture_output=True,
    text=True,
    timeout=300
)

print("EXIT CODE:", result.returncode)
print("STDOUT LENGTH:", len(result.stdout))
print("STDERR LENGTH:", len(result.stderr))
print("\n=== STDOUT ===")
print(result.stdout[-5000:] if len(result.stdout) > 5000 else result.stdout)
print("\n=== STDERR ===")
print(result.stderr[-2000:] if len(result.stderr) > 2000 else result.stderr)