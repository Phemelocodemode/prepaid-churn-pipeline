"""Bronze on Snowflake: upload the raw files to a stage, then COPY each one in once, all as text.

python snowflake_version/load.py --until 2026-09-30   loads only files up to that day
Needs SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER and SNOWFLAKE_KEY_FILE.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import snowflake.connector

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
sys.path.insert(0, str(ROOT / "pipeline"))
from ingest import FEEDS  # noqa: E402  (same columns as the DuckDB version)

CSV = "file_format = (type = csv skip_header = 1 field_optionally_enclosed_by = '\"' empty_field_as_null = true)"


def connect():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"], private_key_file=os.environ["SNOWFLAKE_KEY_FILE"],
        authenticator="SNOWFLAKE_JWT", role="TELCO_PIPELINE", warehouse="TELCO_WH", database="TELCO", autocommit=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", default="9999-12-31", help="ignore files dated after this day (YYYY-MM-DD)")
    until = ap.parse_args().until
    con = connect()
    run = con.cursor().execute
    run("create schema if not exists bronze")
    run("use schema bronze")
    run("create stage if not exists landing")
    run("create table if not exists loaded_files (source_file varchar, loaded_at timestamp_ntz)")

    for feed, cols in FEEDS.items():
        run(f"create table if not exists {feed} ({', '.join(c + ' varchar' for c in cols)}, source_file varchar)")
        done = {r[0] for r in run("select source_file from loaded_files").fetchall()}
        files = [f.name for f in sorted((RAW / feed).glob("*.csv")) if f.stem.split("_")[1] <= until]
        new = [f for f in files if f not in done]
        if new:  # rows and file names are committed together, so a crash can't leave half a load behind
            run(f"put 'file://{(RAW / feed).as_posix()}/*.csv' @landing/{feed} parallel = 8 overwrite = false")
            names = ", ".join(f"'{f}.gz'" for f in new)
            picks = ", ".join(f"${i + 1}" for i in range(len(cols)))
            run("begin")
            run(f"""copy into {feed} from (select {picks}, replace(split_part(metadata$filename, '/', -1), '.gz', '') from @landing/{feed}/)
                    files = ({names}) {CSV} on_error = abort_statement""")
            run(f"""insert into loaded_files select distinct source_file, current_timestamp()::timestamp_ntz from {feed}
                    where source_file not in (select source_file from loaded_files)""")
            run("commit")
        print(f"bronze: {feed}: {len(new)} new files, {len(files) - len(new)} already there")

    for name in ("customers", "number_assignments", "complaints"):
        cols = (RAW / f"{name}.csv").read_text(encoding="utf-8").split("\n", 1)[0].strip().split(",")
        run(f"put 'file://{(RAW / name).as_posix()}.csv' @landing/lists overwrite = true")
        run(f"create or replace table {name} ({', '.join(c + ' varchar' for c in cols)})")
        run(f"copy into {name} from @landing/lists/ files = ('{name}.csv.gz') {CSV}")
    totals = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    run("create or replace table manifest as select " + ", ".join(f"{v} as {k}" for k, v in totals.items()))
    con.commit()
    con.close()


if __name__ == "__main__":
    main()
