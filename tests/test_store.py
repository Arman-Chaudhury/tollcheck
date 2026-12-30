from datetime import date

import pytest

from tollcheck import store

DAY = date(2024, 3, 5)


def total(db, table="preliminary"):
    return db.execute(f"SELECT coalesce(sum(crossings), 0) FROM {table}").fetchone()[0]


def test_saves_typed_rows(db, final_row):
    assert store.save_day(db, "reconciled", DAY, [final_row(10), final_row(5, hour=9)]) == 15
    row = db.execute("SELECT crossing_date, crossing_hour, crossings, revenue FROM reconciled ORDER BY 2").fetchone()
    assert (row[0], row[1], row[2], str(row[3])) == (DAY, 8, 10, "69.40")


def test_loading_a_day_twice_does_not_double_it(db, prelim_row):
    store.save_day(db, "preliminary", DAY, [prelim_row(10)])
    store.save_day(db, "preliminary", DAY, [prelim_row(12)])
    assert total(db) == 12
    assert store.loaded_days(db, "preliminary") == {DAY}
    assert store.loaded_days(db, "reconciled") == set()


def test_failed_save_keeps_the_old_day(db, prelim_row):
    store.save_day(db, "preliminary", DAY, [prelim_row(10)])
    with pytest.raises(Exception):
        store.save_day(db, "preliminary", DAY, [prelim_row(12, hour=8, vehicle_class="car")])
    assert total(db) == 10


def test_missing_column_is_an_error(db, prelim_row):
    row = prelim_row()
    del row["direction"]
    with pytest.raises(KeyError):
        store.save_day(db, "preliminary", DAY, [row])


def test_row_from_another_day_is_an_error(db, prelim_row):
    with pytest.raises(ValueError):
        store.save_day(db, "preliminary", DAY, [prelim_row(day="2024-03-06")])
