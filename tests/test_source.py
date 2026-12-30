from datetime import date

import httpx
import pytest

from tollcheck import cli, source, store

DAY = date(2024, 3, 5)


def client(*replies):
    """A client that answers with each reply in turn, then repeats the last."""
    replies = list(replies)
    seen = []

    def handle(request):
        seen.append(request)
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        return reply(request) if callable(reply) else reply

    c = httpx.Client(transport=httpx.MockTransport(handle))
    c.seen = seen
    return c


def test_asks_for_the_local_date(prelim_row):
    c = client(httpx.Response(200, json=[prelim_row()]))
    assert len(source.fetch_day(c, "preliminary", DAY)) == 1
    assert c.seen[0].url.params["$where"] == "date = '2024-03-05T00:00:00'"
    assert "ebfx-2m7v" in c.seen[0].url.path


def test_retries_a_busy_server(prelim_row):
    c = client(httpx.Response(503), httpx.Response(200, json=[prelim_row()]))
    assert len(source.fetch_day(c, "preliminary", DAY, pause=0)) == 1


def test_gives_up_after_the_last_try():
    c = client(httpx.Response(503))
    with pytest.raises(source.SourceError):
        source.fetch_day(c, "preliminary", DAY, attempts=2, pause=0)
    assert len(c.seen) == 2


def test_empty_day_is_an_error():
    with pytest.raises(source.SourceError, match="no rows"):
        source.fetch_day(client(httpx.Response(200, json=[])), "preliminary", DAY)


def test_cut_off_day_is_an_error(prelim_row, monkeypatch):
    monkeypatch.setattr(source, "PAGE", 2)
    with pytest.raises(source.SourceError, match="missing"):
        source.fetch_day(client(httpx.Response(200, json=[prelim_row()] * 2)), "preliminary", DAY)


def test_load_retries_only_what_failed(db, prelim_row, final_row):
    def reply(request):
        day = request.url.params["$where"][8:18]
        if "rtih-nq26" in request.url.path:
            return httpx.Response(200, json=[final_row(day=day)] if day == "2024-03-05" else [])
        return httpx.Response(200, json=[prelim_row(day=day)])

    c = client(reply)
    end = date(2024, 3, 6)
    assert cli.load(db, c, DAY, end, out=lambda _: None) == 1
    assert store.loaded_days(db, "reconciled") == {DAY}
    c.seen.clear()
    cli.load(db, c, DAY, end, out=lambda _: None)
    assert len(c.seen) == 1  # only the failed day is asked for again
