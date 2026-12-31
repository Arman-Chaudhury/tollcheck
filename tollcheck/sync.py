"""Brings the lake up to date, then writes a fresh report next to the data."""

import tempfile
from datetime import date, timedelta
from pathlib import Path

from . import reconcile, source, store


def raw_name(dataset: str, day: date) -> str:
    return f"raw/{dataset}/{day}.parquet"


def saved_days(lake, dataset: str) -> set[date]:
    return {date.fromisoformat(Path(name).stem) for name in lake.list(f"raw/{dataset}/")}


def push_day(db, lake, dataset: str, day: date) -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "day.parquet"
        db.table(dataset).filter(f"crossing_date = DATE '{day}'").write_parquet(str(path))
        lake.write(raw_name(dataset, day), path.read_bytes())


def pull_day(db, lake, dataset: str, day: date) -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "day.parquet"
        path.write_bytes(lake.read(raw_name(dataset, day)))
        store.restore_day(db, dataset, day, path)


def fill(db, client, lake, dataset: str, days: list[date], out=print) -> int:
    """Download the days the lake does not have. Returns how many failed."""
    have, failed = saved_days(lake, dataset), 0
    for day in days:
        if day in have:
            continue
        try:
            crossings = store.save_day(db, dataset, day, source.fetch_day(client, dataset, day))
        except source.SourceError as e:
            failed += 1
            out(f"{dataset:<12} {day}  FAILED: {e}")
            continue
        push_day(db, lake, dataset, day)
        out(f"{dataset:<12} {day}  {crossings:>9,} crossings saved")
    return failed


def recent_days(client, dataset: str, count: int) -> list[date]:
    """The last `count` days the MTA has published for a dataset."""
    last = source.latest_day(client, dataset)
    return [last - timedelta(n) for n in reversed(range(count))]


def write_report(db, lake) -> str:
    """Report on every day the lake holds from both datasets."""
    both = set.intersection(*(saved_days(lake, d) for d in source.DATASETS))
    for dataset in source.DATASETS:
        for day in sorted(both - store.loaded_days(db, dataset)):
            pull_day(db, lake, dataset, day)
    text = reconcile.report(db)
    lake.write("reports/latest.txt", (text + "\n").encode())
    return text
