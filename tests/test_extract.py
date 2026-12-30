import io
import json
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

import pytest

from pipeline import extract

DELHI = {"city": "Delhi", "latitude": 28.65, "longitude": 77.23}
BODY = {
    "daily": {
        "time": ["2026-12-01", "2026-12-02"],
        "temperature_2m_max": [23.2, None],
        "temperature_2m_min": [10.4, 10.8],
        "temperature_2m_mean": [16.1, 16.6],
        "precipitation_sum": [0.0, 2.0],
        "wind_speed_10m_max": [6.7, 5.7],
    }
}


class FakeResponse(io.BytesIO):
    headers = {"X-RateLimit-Cost": "2.0"}


def ok():
    return FakeResponse(json.dumps(BODY).encode())


def http_error(code):
    return HTTPError("url", code, "error", {}, io.BytesIO(b'{"reason":"bad date"}'))


@pytest.fixture
def api(monkeypatch):
    """Replace the network and the clock. Tests queue the replies the API should give."""

    fake = SimpleNamespace(replies=[], urls=[], sleeps=[])

    def fake_urlopen(url, timeout):
        fake.urls.append(url)
        reply = fake.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(extract, "urlopen", fake_urlopen)
    monkeypatch.setattr(extract.time, "sleep", fake.sleeps.append)
    return fake


def fetch():
    return extract.fetch_daily_weather(DELHI, "2026-12-01", "2026-12-02")


def test_config_has_14_unique_cities_inside_india():
    cities = extract.load_cities()
    assert len({c["city"] for c in cities}) == len(cities) == 14
    assert all(6 < c["latitude"] < 38 and 68 < c["longitude"] < 98 for c in cities)


def test_returns_one_row_per_day(api):
    api.replies = [ok()]
    rows = fetch()
    assert rows[0] == {
        "city": "Delhi",
        "date": "2026-12-01",
        "temperature_2m_max": 23.2,
        "temperature_2m_min": 10.4,
        "temperature_2m_mean": 16.1,
        "precipitation_sum": 0.0,
        "wind_speed_10m_max": 6.7,
    }
    assert [r["date"] for r in rows] == ["2026-12-01", "2026-12-02"]
    assert rows[1]["temperature_2m_max"] is None

    query = parse_qs(urlparse(api.urls[0]).query)
    assert query["latitude"] == ["28.65"]
    assert query["start_date"] == ["2026-12-01"]
    assert query["end_date"] == ["2026-12-02"]
    assert query["timezone"] == ["Asia/Kolkata"]
    assert query["models"] == ["era5"]


def test_waits_in_proportion_to_calls_used(api):
    api.replies = [ok()]
    fetch()
    assert api.sleeps == [2 * extract.SECONDS_PER_CALL]


@pytest.mark.parametrize("failure", [http_error(429), http_error(503), URLError("offline"), TimeoutError()])
def test_retries_temporary_failures(api, failure):
    api.replies = [failure, ok()]
    assert len(fetch()) == 2
    assert api.sleeps[0] == extract.RETRY_WAITS[0]


def test_gives_up_after_all_retries(api):
    api.replies = [URLError("offline") for _ in range(4)]
    with pytest.raises(URLError):
        fetch()
    assert len(api.urls) == 4
    assert api.sleeps == extract.RETRY_WAITS


def test_does_not_retry_a_bad_request(api):
    api.replies = [http_error(400)]
    with pytest.raises(ValueError, match="bad date"):
        fetch()
    assert len(api.urls) == 1
