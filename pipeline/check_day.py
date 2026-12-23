"""Stop the run if a day's file is much smaller than usual: python pipeline/check_day.py 2026-11-01
Half a file loads without any error, and would make thousands of customers look like they went quiet."""
import os
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB = os.environ.get("TELCO_DB", str(ROOT / "data" / "telco.duckdb"))
SMALLEST = 0.5  # of a normal day. The real files stay between 0.89 and 1.19.


def main():
    day = sys.argv[1]
    con = duckdb.connect(DB, read_only=True)
    bad = False
    for feed in ("recharges", "usage"):
        rows = con.execute(f"select count(*) from bronze.{feed} where source_file = ?", [f"{feed}_{day}.csv"]).fetchone()[0]
        normal = con.execute(f"""select median(n) from (select count(*) as n from bronze.{feed}
            where source_file < ? group by source_file order by source_file desc limit 28)""", [f"{feed}_{day}.csv"]).fetchone()[0]
        small = rows == 0 or (normal is not None and rows < SMALLEST * normal)
        print(f"{feed} {day}: {rows:,} rows, a normal day has {normal or 0:,.0f}{'  <-- TOO SMALL' if small else ''}")
        bad |= small
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
