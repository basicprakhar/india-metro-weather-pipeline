from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from pipeline import backfill as module
from pipeline.extract import DAILY_VARIABLES

END = date(1992, 1, 3)


@pytest.fixture
def api(monkeypatch):
    """Two cities, history from 1991-12-30, and an API that can fail or have empty days."""
    fake = SimpleNamespace(requests=[], fail_on=None, empty_days=set())

    def fake_fetch(city, start, end):
        fake.requests.append((city["city"], start, end))
        if len(fake.requests) == fake.fail_on:
            raise OSError("offline")
        days = [start + timedelta(days=n) for n in range((end - start).days + 1)]
        return [
            {
                "city": city["city"],
                "date": day.isoformat(),
                **dict.fromkeys(DAILY_VARIABLES, None if day in fake.empty_days else 1.0),
            }
            for day in days
        ]

    monkeypatch.setattr(module, "START_DATE", date(1991, 12, 30))
    monkeypatch.setattr(module, "load_cities", lambda: [{"city": "Delhi"}, {"city": "Agra"}])
    monkeypatch.setattr(module, "fetch_daily_weather", fake_fetch)
    return fake


@pytest.fixture
def path(tmp_path):
    return tmp_path / "weather.parquet"


ALL_REQUESTS = [
    ("Delhi", date(1991, 12, 30), date(1991, 12, 31)),
    ("Delhi", date(1992, 1, 1), END),
    ("Agra", date(1991, 12, 30), date(1991, 12, 31)),
    ("Agra", date(1992, 1, 1), END),
]


def test_loads_every_day_one_year_per_request(api, path):
    module.backfill(END, path)
    assert api.requests == ALL_REQUESTS
    assert module.missing_days("Delhi", END, path) == module.missing_days("Agra", END, path) == []


def test_continues_from_where_it_stopped(api, path):
    api.fail_on = 3
    with pytest.raises(OSError):
        module.backfill(END, path)

    api.requests, api.fail_on = [], None
    module.backfill(END, path)
    assert api.requests == ALL_REQUESTS[2:]


def test_second_full_run_makes_no_requests(api, path):
    module.backfill(END, path)
    api.requests = []
    module.backfill(END, path)
    assert api.requests == []


def test_empty_day_is_reported_missing_and_fetched_again(api, path):
    gap = date(1992, 1, 2)
    api.empty_days = {gap}
    module.backfill(END, path)
    assert module.missing_days("Delhi", END, path) == [gap]

    api.requests, api.empty_days = [], set()
    module.backfill(END, path)
    assert api.requests == [("Delhi", gap, gap), ("Agra", gap, gap)]
    assert module.missing_days("Delhi", END, path) == []
