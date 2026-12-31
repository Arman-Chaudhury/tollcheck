"""Reports on where the preliminary and reconciled counts disagree."""

from . import store


def prepare(db) -> None:
    db.execute(store.sql("reconcile.sql"))


def by_bridge(db) -> list[tuple]:
    """(bridge, preliminary, reconciled, net, switched), biggest total disagreement first."""
    return db.execute("""
        WITH names AS (SELECT facility_id, max(facility) AS bridge FROM reconciled GROUP BY facility_id)
        SELECT bridge, sum(preliminary)::BIGINT, sum(reconciled)::BIGINT, sum(net)::BIGINT, sum(switched)::BIGINT
        FROM bridge_hours LEFT JOIN names USING (facility_id)
        GROUP BY facility_id, bridge
        ORDER BY (abs(sum(net)) + sum(switched)) / nullif(sum(preliminary), 0) DESC, bridge
    """).fetchall()


def switched_by_hour(db, minimum=0.01) -> list[tuple]:
    """(bridge, is weekday, hour, preliminary, switched) where at least `minimum` of the hour switched."""
    return db.execute("""
        WITH names AS (SELECT facility_id, max(facility) AS bridge FROM reconciled GROUP BY facility_id)
        SELECT bridge, isodow(crossing_date) <= 5 AS weekday, crossing_hour,
               sum(preliminary)::BIGINT AS before, sum(switched)::BIGINT AS moved
        FROM bridge_hours LEFT JOIN names USING (facility_id)
        GROUP BY ALL
        HAVING sum(switched) >= ? * sum(preliminary) AND sum(switched) > 0
        ORDER BY bridge, weekday DESC, crossing_hour
    """, [minimum]).fetchall()


def period(db) -> tuple:
    """(first day, last day, number of days) that can be compared."""
    return db.execute("SELECT min(crossing_date), max(crossing_date), count(DISTINCT crossing_date) FROM comparison").fetchone()


def percent(part: int, whole: int) -> str:
    return f"{part / whole * 100:.2f}%" if whole else "n/a"


def report(db) -> str:
    prepare(db)
    first, last, n = period(db)
    if not n:
        return "Nothing to compare yet. Load the same days from both datasets first."
    rows = by_bridge(db)
    total = ("Total", *(sum(r[i] for r in rows) for i in range(1, 5)))
    lines = [f"{first} to {last} ({n} days)", "",
             f"{'Bridge or tunnel':<34}{'Preliminary':>13}{'Reconciled':>13}{'Net':>10}{'':>9}{'Switched':>10}{'':>8}"]
    for name, before, after, net, switched in [*rows, total]:
        lines.append(f"{name or 'Unknown':<34}{before:>13,}{after:>13,}{net:>+10,}{percent(net, before):>9}"
                     f"{switched:>10,}{percent(switched, before):>8}")
    hours = switched_by_hour(db)
    if hours:
        lines += ["", "Hours where 1% or more switched direction", ""]
        for name, weekday, hour, before, switched in hours:
            lines.append(f"{name or 'Unknown':<24}{'weekday' if weekday else 'weekend':<9}{hour:02}:00"
                         f"{switched:>10,}{percent(switched, before):>8}")
    return "\n".join(lines)
