"""The local DuckDB database."""

from datetime import date
from importlib.resources import files
from pathlib import Path

import duckdb

COLUMNS = {
    "preliminary": ["date", "hour", "facility_id", "facility", "direction", "vehicle_class",
                    "payment_method", "traffic_count", "transit_timestamp"],
    "reconciled": ["date", "hour", "facility_id", "facility", "direction", "vehicle_class",
                   "payment_method", "transaction_type", "traffic_count", "revenue_collected", "transit_timestamp"],
}


def sql(name: str) -> str:
    return files("tollcheck").joinpath("sql", name).read_text()


def connect(path: Path | str) -> duckdb.DuckDBPyConnection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect(str(path))
    db.execute(sql("schema.sql"))
    return db


def save_day(db, dataset: str, day: date, rows: list[dict]) -> int:
    """Replace one day of one dataset. All or nothing, so reruns never double count."""
    columns = COLUMNS[dataset]  # also rejects any name that is not one of our two tables
    by_column = [[] for _ in columns]
    for row in rows:
        if row["date"][:10] != day.isoformat():
            raise ValueError(f"{dataset} row dated {row['date'][:10]} in the {day} download")
        # A missing column raises KeyError here, rather than loading as a silent blank.
        for values, c in zip(by_column, columns):
            values.append(row[c])
    crossings = sum(int(row["traffic_count"]) for row in rows)

    db.begin()
    try:
        db.execute(f"DELETE FROM {dataset} WHERE crossing_date = ?", [day])
        # One list per column: about 20 times faster than inserting row by row.
        db.execute(f"INSERT INTO {dataset} SELECT {', '.join(['unnest(?::VARCHAR[])'] * len(columns))}", by_column)
        db.execute("INSERT OR REPLACE INTO loads (dataset, day, row_count, crossings) VALUES (?, ?, ?, ?)",
                   [dataset, day, len(rows), crossings])
        db.commit()
    except Exception:
        db.rollback()
        raise
    return crossings


def restore_day(db, dataset: str, day: date, parquet: Path) -> None:
    """Load one day back from a file that save_day's data was written to."""
    if dataset not in COLUMNS:
        raise KeyError(dataset)
    db.begin()
    try:
        db.execute(f"DELETE FROM {dataset} WHERE crossing_date = ?", [day])
        db.execute(f"INSERT INTO {dataset} BY NAME SELECT * FROM read_parquet(?)", [str(parquet)])
        db.execute(f"""INSERT OR REPLACE INTO loads (dataset, day, row_count, crossings)
                       SELECT ?, ?, count(*), sum(crossings) FROM {dataset} WHERE crossing_date = ?""", [dataset, day, day])
        db.commit()
    except Exception:
        db.rollback()
        raise


def loaded_days(db, dataset: str) -> set[date]:
    return {d for (d,) in db.execute("SELECT day FROM loads WHERE dataset = ?", [dataset]).fetchall()}
