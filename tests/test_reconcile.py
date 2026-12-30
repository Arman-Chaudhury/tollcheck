from datetime import date

import pytest

from tollcheck import reconcile, store

DAY = date(2024, 3, 5)
IN, OUT = "Westbound to Manhattan", "Eastbound to Queens"


@pytest.fixture
def compare(db, prelim_row, final_row):
    """Load both files from [(count, changes)] and return the bridge-hour rows."""
    def run(first, final):
        store.save_day(db, "preliminary", DAY, [prelim_row(n, **c) for n, c in first])
        store.save_day(db, "reconciled", DAY, [final_row(n, **c) for n, c in final])
        reconcile.prepare(db)
        return db.execute("SELECT preliminary, reconciled, net, switched FROM bridge_hours ORDER BY crossing_hour").fetchall()
    return run


def test_matching_counts(compare):
    assert compare([(100, {})], [(100, {})]) == [(100, 100, 0, 0)]


def test_removed_crossings_are_net(compare):
    assert compare([(100, {})], [(95, {})]) == [(100, 95, -5, 0)]


def test_switched_direction_is_found_even_when_the_total_matches(compare):
    rows = compare([(100, {"direction": IN}), (50, {"direction": OUT})], [(60, {"direction": IN}), (90, {"direction": OUT})])
    assert rows == [(150, 150, 0, 40)]


def test_switched_and_removed_together(compare):
    rows = compare([(100, {"direction": IN}), (50, {"direction": OUT})], [(0, {"direction": IN}), (140, {"direction": OUT})])
    assert rows == [(150, 140, -10, 90)]


def test_losing_from_both_directions_is_not_a_switch(compare):
    rows = compare([(100, {"direction": IN}), (50, {"direction": OUT})], [(98, {"direction": IN}), (49, {"direction": OUT})])
    assert rows == [(150, 147, -3, 0)]


def test_rows_in_only_one_file_are_kept(compare):
    assert compare([(5, {"hour": 7})], [(8, {"hour": 9})]) == [(5, 0, -5, 0), (0, 8, 8, 0)]


def test_payment_types_do_not_multiply_the_count(compare):
    first = [(60, {"payment_method": "E-ZPass"}), (40, {"payment_method": "Tolls by Mail"})]
    final = [(60, {}), (30, {"payment_method": "Tolls by Mail"}), (10, {"payment_method": "Customer Unbillable"})]
    assert compare(first, final) == [(100, 100, 0, 0)]


def test_hours_match_despite_the_time_zone_difference(compare):
    # The fixtures stamp 8am as 13:00 in the preliminary file and 08:00 in the final one.
    assert len(compare([(10, {})], [(10, {})])) == 1


def test_day_loaded_from_one_file_is_left_out(db, prelim_row):
    store.save_day(db, "preliminary", DAY, [prelim_row(100)])
    assert "Nothing to compare" in reconcile.report(db)


def test_report_totals(db, compare):
    compare([(100, {"direction": IN}), (50, {"direction": OUT})], [(60, {"direction": IN}), (85, {"direction": OUT})])
    [total] = [line.split() for line in reconcile.report(db).splitlines() if line.startswith("Total")]
    assert total == ["Total", "150", "145", "-5", "-3.33%", "35", "23.33%"]


def test_switched_hours_leave_out_quiet_ones(db, compare):
    compare([(100, {"direction": IN}), (100, {"direction": OUT}), (500, {"hour": 9, "direction": IN}), (500, {"hour": 9, "direction": OUT})],
            [(60, {"direction": IN}), (140, {"direction": OUT}), (499, {"hour": 9, "direction": IN}), (501, {"hour": 9, "direction": OUT})])
    assert reconcile.switched_by_hour(db) == [("Queens Midtown Tunnel", True, 8, 200, 40)]
