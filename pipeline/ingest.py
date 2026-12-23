"""Bronze: load the raw files into DuckDB exactly as they arrived (all text), once per file.

python pipeline/ingest.py --until 2026-09-30   loads only files up to that day (to practise daily runs)
"""
import argparse
import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DB = os.environ.get("TELCO_DB", str(ROOT / "data" / "telco.duckdb"))
FEEDS = {
    "recharges": ["recharge_id", "msisdn", "recharge_ts", "amount", "product", "channel", "status"],
    "usage": ["msisdn", "usage_date", "version", "calls", "dropped_calls", "minutes", "sms", "data_volume"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", default="9999-12-31", help="ignore files dated after this day (YYYY-MM-DD)")
    until = ap.parse_args().until
    con = duckdb.connect(DB)
    con.execute("create schema if not exists bronze")
    con.execute("create table if not exists bronze.loaded_files (source_file varchar primary key, loaded_at timestamp)")
    for feed, cols in FEEDS.items():
        con.execute(f"create table if not exists bronze.{feed} ({', '.join(c + ' varchar' for c in cols)}, source_file varchar)")
        done = {r[0] for r in con.execute("select source_file from bronze.loaded_files").fetchall()}
        files = [f for f in sorted((RAW / feed).glob("*.csv")) if f.stem.split("_")[1] <= until]
        new = [f for f in files if f.name not in done]
        if new:  # rows and file names go in together, so a crash can't leave half a load behind
            con.execute("begin")
            con.execute(f"""insert into bronze.{feed} select {', '.join(cols)}, parse_filename(filename)
                from read_csv(?, header = true, all_varchar = true, filename = true)""", [[f.as_posix() for f in new]])
            con.executemany("insert into bronze.loaded_files values (?, now()::timestamp)", [[f.name] for f in new])
            con.execute("commit")
        print(f"bronze: {feed}: {len(new)} new files, {len(files) - len(new)} already there")
    for name in ("customers", "number_assignments", "complaints"):
        con.execute(f"create or replace table bronze.{name} as select * from read_csv(?, header = true, all_varchar = true)",
                    [(RAW / f"{name}.csv").as_posix()])
    con.execute("create or replace table bronze.manifest as select * from read_json_auto(?)", [(RAW / "manifest.json").as_posix()])


if __name__ == "__main__":
    main()
