"""Command line: tollcheck load START END, then tollcheck report"""

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx

from . import reconcile, source, store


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
    args = parser.parse_args(argv)

    if args.command == "report":
        with store.connect(args.db) as db:
            print(reconcile.report(db))
        return 0

    if args.end < args.start:
        parser.error("END is before START")

    with store.connect(args.db) as db, httpx.Client(timeout=60) as client:
        failed = load(db, client, args.start, args.end, args.refresh)
    if failed:
        print(f"{failed} day(s) failed. Run the same command again to retry only those.", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
