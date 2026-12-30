import pytest

from tollcheck import store


@pytest.fixture
def db():
    with store.connect(":memory:") as connection:
        yield connection


@pytest.fixture
def prelim_row():
    def make(count=10, day="2024-03-05", hour=8, **changes):
        return {
            "date": f"{day}T00:00:00.000", "hour": str(hour), "transit_timestamp": f"{day}T{hour + 5:02}:00:00.000",
            "facility_id": "27", "facility": "Queens Midtown Tunnel", "direction": "Westbound to Manhattan",
            "vehicle_class": "31", "payment_method": "E-ZPass", "traffic_count": str(count), **changes,
        }
    return make


@pytest.fixture
def final_row(prelim_row):
    def make(count=10, day="2024-03-05", hour=8, **changes):
        extra = {"transaction_type": "Home (NYCSC)", "revenue_collected": "69.40",
                 "transit_timestamp": f"{day}T{hour:02}:00:00.000"}
        return {**prelim_row(count, day, hour), **extra, **changes}
    return make
