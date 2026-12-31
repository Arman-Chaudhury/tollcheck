"""Command line: tollcheck load START END, then tollcheck report, or tollcheck sync for a shared lake"""

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx

from . import lake as lakes
from . import reconcile, source, store, sync


def days(start: date, end: date) -> list[date]:
    if end < start:
        raise ValueError("END is before START")
    return [start + timedelta(n) for n in range((end - start).days + 1)]


def load(db, client, start: date, end: date, refresh: bool = False, out=print) -> int:
    """Load every day not already loaded. Returns how many downloads failed."""
    failed = 0
    for dataset in source.DATASETS:
        have = set() if refresh else store.loaded_days(db, dataset)
        for day in days(start, end):
            if day in have:
                continue
            try:
                crossings = store.save_day(db, dataset, day, source.fetch_day(client, dataset, day))
                out(f"{dataset:<12} {day}  {crossings:>9,} crossings")
            except source.SourceError as e:
                failed += 1
                out(f"{dataset:<12} {day}  FAILED: {e}")
    return failed


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="tollcheck")
    parser.add_argument("--db", type=Path, default=Path("data/tolls.duckdb"))
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("load", help="download both datasets for a range of days")
    p.add_argument("start", type=date.fromisoformat)
    p.add_argument("end", type=date.fromisoformat)
    p.add_argument("--refresh", action="store_true", help="download days again even if already loaded")
    commands.add_parser("report", help="show where the two counts disagree, by bridge")
    p = commands.add_parser("sync", help="bring a shared data lake up to date and write the report there")
    p.add_argument("--lake", required=True, help="a folder, or https://ACCOUNT.blob.core.windows.net/CONTAINER")
    p.add_argument("--recent", type=int, default=30, help="how many recent preliminary days to keep filled (default 30)")
    p.add_argument("--compare", nargs=2, type=date.fromisoformat, metavar=("START", "END"),
                   help="also fill these days from both datasets, so they can be compared")
    args = parser.parse_args(argv)

    if args.command == "report":
        with store.connect(args.db) as db:
            print(reconcile.report(db))
        return 0

    if args.command == "sync":
        if args.compare and args.compare[1] < args.compare[0]:
            parser.error("END is before START")
        lake = lakes.open_lake(args.lake)
        with store.connect(":memory:") as db, httpx.Client(timeout=60) as client:
            failed = sync.fill(db, client, lake, "preliminary", sync.recent_days(client, "preliminary", args.recent))
            for dataset in source.DATASETS if args.compare else []:
                failed += sync.fill(db, client, lake, dataset, days(*args.compare))
            print(sync.write_report(db, lake))
        return 1 if failed else 0

    if args.end < args.start:
        parser.error("END is before START")

    with store.connect(args.db) as db, httpx.Client(timeout=60) as client:
        failed = load(db, client, args.start, args.end, args.refresh)
    if failed:
        print(f"{failed} day(s) failed. Run the same command again to retry only those.", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
