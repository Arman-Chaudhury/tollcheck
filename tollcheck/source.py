"""Downloads one day of toll crossings from New York State's open data site."""

import time
from datetime import date

import httpx

DATASETS = {
    "preliminary": "ebfx-2m7v",  # MTA Bridges and Tunnels Hourly Crossings
    "reconciled": "rtih-nq26",  # MTA Bridges & Tunnels Hourly Reconciled Crossings
}
URL = "https://data.ny.gov/resource/{}.json"
PAGE = 50_000
RETRYABLE = {429, 500, 502, 503, 504}


class SourceError(Exception):
    pass


def fetch_day(client: httpx.Client, dataset: str, day: date, attempts: int = 4, pause: float = 1.0) -> list[dict]:
    """Every published row for one day. Raises if the day is empty or cut off."""
    params = {"$where": f"date = '{day}T00:00:00'", "$limit": str(PAGE)}
    rows = _get(client, URL.format(DATASETS[dataset]), params, attempts, pause)
    if not rows:
        raise SourceError(f"{dataset} has no rows for {day}")
    if len(rows) >= PAGE:
        raise SourceError(f"{dataset} returned {len(rows)} rows for {day}, so some may be missing")
    return rows


def latest_day(client: httpx.Client, dataset: str, attempts: int = 4, pause: float = 1.0) -> date:
    """The most recent day the MTA has published."""
    rows = _get(client, URL.format(DATASETS[dataset]), {"$select": "max(date) AS last"}, attempts, pause)
    return date.fromisoformat(rows[0]["last"][:10])


def _get(client, url, params, attempts, pause):
    for attempt in range(1, attempts + 1):
        try:
            response = client.get(url, params=params)
            if response.status_code not in RETRYABLE:
                response.raise_for_status()
                return response.json()
            problem = f"HTTP {response.status_code}"
        except httpx.TransportError as e:
            problem = type(e).__name__
        if attempt < attempts:
            time.sleep(pause * 2 ** (attempt - 1))
    raise SourceError(f"gave up after {attempts} tries: {problem}")
