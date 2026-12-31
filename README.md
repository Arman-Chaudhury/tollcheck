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

## Compare the counts

```sh
.venv/bin/tollcheck report
```

The report splits each difference in two:

- **Net** is crossings added or removed overall.
- **Switched** is crossings that left one direction and showed up in the other.
  It is a minimum, because switches both ways in the same hour cancel out.

The comparison is one SQL file, `tollcheck/sql/reconcile.sql`. Only days loaded
from both datasets are compared.

## What March 2024 shows

- The preliminary count was 28,257,790 and the reconciled count 28,104,101.
  That is 153,689 fewer (0.54%), and every bridge and tunnel went down by
  0.35% to 0.84%.
- At least 225,407 crossings switched direction, more than the net change. All
  of them were at the Hugh L. Carey Tunnel (8.9% of its crossings) and the
  Queens Midtown Tunnel (2.0%), and 99% were on weekdays.
- The totals hide this. The Queens Midtown Tunnel is only 0.6% lower overall,
  but between 8 and 10am on weekdays about 16% of its crossings change direction.

The likely cause is reversible lanes. The hours line up with rush hour, and the
MTA has said it
[adds a third Brooklyn-bound lane](https://www.mta.info/press-release/mta-adds-third-brooklyn-bound-lane-hugh-l-carey-tunnel-expected-shorten-bus-customers)
at the Carey Tunnel in the afternoon. The two files may label a reversed lane
differently. The data cannot prove that, and it does not say which file has the
direction right, so "reconciled" should not be read as "correct" here.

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
