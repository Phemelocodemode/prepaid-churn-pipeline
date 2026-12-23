"""Wait until Airflow has finished N runs, and fail unless they all ended as expected.

python .github/wait_for_runs.py 4 success [first day, e.g. 2026-12-01]
"""
import json
import subprocess
import sys
import time

count, expected, since = int(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "2026-01-01"
runs = []
for _ in range(60):
    out = subprocess.run(["airflow", "dags", "list-runs", "prepaid_churn_daily", "-o", "json"], capture_output=True, text=True)
    start = out.stdout.find("[{")
    runs = json.loads(out.stdout[start:]) if start >= 0 else []
    runs = [r for r in runs if r["logical_date"] >= since]
    if len(runs) >= count and all(r["state"] in ("success", "failed") for r in runs):
        break
    time.sleep(5)
for r in sorted(runs, key=lambda r: r["logical_date"]):
    print(r["logical_date"], r["state"], r["start_date"], "->", r["end_date"])
if runs:
    open("run_id.txt", "w").write(runs[0]["run_id"])
if len(runs) != count or any(r["state"] != expected for r in runs):
    print(out.stdout[-1500:], out.stderr[-1500:])
    sys.exit(f"expected {count} runs to end as {expected}")
