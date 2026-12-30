# tollcheck

The MTA publishes its bridge and tunnel crossings twice: a preliminary count
within a couple of weeks, and a reconciled count after billing is settled.
tollcheck downloads both and shows where they disagree.

I built it because travelers at JFK ask me what a cab will cost and when to
leave, and I wanted to understand the toll data before I relied on it in
[TripCompare NYC](https://github.com/Arman-Chaudhury/tripcompare-nyc).

## Setup

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

## Load data

```sh
.venv/bin/tollcheck load 2024-03-01 2024-03-31
```

This saves every published row to `data/tolls.duckdb`. A day is replaced whole,
so running it twice never double counts. If a download fails, run the same
command again and it asks only for the days it is missing. Days that already
loaded are skipped unless you pass `--refresh`.

A day that comes back empty, cut off, or missing a column is an error, not a
quiet gap.

## The time zone trap

Both files have a `transit_timestamp`, but the preliminary one is in UTC and
the reconciled one is in New York time. Joining on it lines 8am up with 3am or
4am. tollcheck uses the `date` and `hour` columns, which are New York time in
both.

## Data

| Dataset | ID | Covers |
|---|---|---|
| [Hourly Crossings](https://data.ny.gov/d/ebfx-2m7v) (preliminary) | `ebfx-2m7v` | 2019 to about two weeks ago |
| [Hourly Reconciled Crossings](https://data.ny.gov/d/rtih-nq26) | `rtih-nq26` | 2019 to 2024 |

These are MTA crossings. The Port Authority runs its own bridges and tunnels
and is not in this data.

## Tests

```sh
.venv/bin/python -m pytest
```
