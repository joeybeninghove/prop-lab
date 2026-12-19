#!/usr/bin/env python3
"""One-time Databento pull for the prop-firm lab.

Front-month continuous 1-minute bars (by volume) for NQ, ES, GC, CL and 6E,
2016-01-01 to 2026-12-18. Prints the exact cost first and asks before buying.
It's a batch job, so Databento bills it once and lets you re-download it free
for 30 days.

Setup (once):
    python3 -m pip install databento
    export DATABENTO_API_KEY=...        # your key; this script never prints it

Run:
    python3 download_databento.py ~/Downloads/databento
"""
import sys
import time
from pathlib import Path

import databento as db

DATASET = "GLBX.MDP3"
SYMBOLS = ["NQ.v.0", "ES.v.0", "GC.v.0", "CL.v.0", "6E.v.0"]
SCHEMA = "ohlcv-1m"
START = "2016-01-01"
END = "2026-12-18"  # exclusive: data through 2026-12-17


def main() -> None:
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "databento").expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    client = db.Historical()  # reads DATABENTO_API_KEY from the environment

    query = dict(dataset=DATASET, symbols=SYMBOLS, stype_in="continuous",
                 schema=SCHEMA, start=START, end=END)
    size = client.metadata.get_billable_size(**query)
    cost = client.metadata.get_cost(**query)
    print(f"{', '.join(SYMBOLS)} {SCHEMA} {START} to {END}")
    print(f"Billable size: {size / 1e9:.2f} GB   Cost: ${cost:,.2f} (before any free credit)")
    if input("Submit this batch job? [y/N] ").strip().lower() != "y":
        print("Nothing submitted.")
        return

    job = client.batch.submit_job(**query, encoding="dbn", compression="zstd",
                                  split_duration="none")
    job_id = job["id"]
    print(f"Submitted job {job_id}. Waiting for it to finish...")
    while True:
        done = {j["id"] for j in client.batch.list_jobs(states="done")}
        if job_id in done:
            break
        time.sleep(15)

    files = client.batch.download(job_id=job_id, output_dir=out_dir)
    print("Downloaded:")
    for f in files:
        print(f"  {f}")


if __name__ == "__main__":
    main()
