from datetime import date

import httpx
import pytest

from tollcheck import cli, lake, source, store, sync

DAY = date(2024, 3, 5)


@pytest.fixture
def folder(tmp_path):
    return lake.FolderLake(tmp_path / "lake")


@pytest.fixture
def client(prelim_row, final_row):
    """A stand-in for the state's site. `client.asked` records each (dataset id, day)."""
    asked = []

    def handle(request):
        dataset = request.url.path.split("/")[-1].removesuffix(".json")
        if "$select" in request.url.params:
            return httpx.Response(200, json=[{"last": "2024-03-06T00:00:00.000"}])
        day = request.url.params["$where"][8:18]
        asked.append((dataset, day))
        make = final_row if dataset == source.DATASETS["reconciled"] else prelim_row
        return httpx.Response(200, json=[make(90 if make is final_row else 100, day=day)])

    c = httpx.Client(transport=httpx.MockTransport(handle))
    c.asked = asked
    return c


def quiet(_):
    pass


def test_a_day_survives_the_round_trip(db, folder, final_row):
    store.save_day(db, "reconciled", DAY, [final_row(10), final_row(5, hour=9)])
    before = db.execute("SELECT * FROM reconciled ORDER BY crossing_hour").fetchall()
    sync.push_day(db, folder, "reconciled", DAY)
    with store.connect(":memory:") as other:
        sync.pull_day(other, folder, "reconciled", DAY)
        assert other.execute("SELECT * FROM reconciled ORDER BY crossing_hour").fetchall() == before
        assert store.loaded_days(other, "reconciled") == {DAY}


def test_second_run_downloads_nothing(db, folder, client):
    assert sync.fill(db, client, folder, "preliminary", [DAY], out=quiet) == 0
    client.asked.clear()
    with store.connect(":memory:") as fresh:  # a new job starts with an empty database
        sync.fill(fresh, client, folder, "preliminary", [DAY], out=quiet)
    assert client.asked == []


def test_failed_day_is_not_saved(db, folder):
    c = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[])))
    assert sync.fill(db, c, folder, "preliminary", [DAY], out=quiet) == 1
    assert sync.saved_days(folder, "preliminary") == set()


def test_recent_days_end_at_the_last_published_day(client):
    assert sync.recent_days(client, "preliminary", 2) == [date(2024, 3, 5), date(2024, 3, 6)]


def test_report_uses_days_saved_by_earlier_runs(db, folder, client):
    for dataset in source.DATASETS:
        sync.fill(db, client, folder, dataset, [DAY], out=quiet)
    sync.fill(db, client, folder, "preliminary", [date(2024, 3, 6)], out=quiet)  # no final count yet
    with store.connect(":memory:") as fresh:
        text = sync.write_report(fresh, folder)
    assert "(1 days)" in text and "-10.00%" in text
    assert folder.read("reports/latest.txt").decode() == text + "\n"


def test_sync_command(tmp_path, client, monkeypatch, capsys):
    monkeypatch.setattr(cli.httpx, "Client", lambda **_: client)
    args = ["sync", "--lake", str(tmp_path), "--recent", "1", "--compare", "2024-03-05", "2024-03-05"]
    assert cli.main(args) == 0
    assert "Total" in capsys.readouterr().out
    assert len(lake.FolderLake(tmp_path).list("raw/")) == 3
