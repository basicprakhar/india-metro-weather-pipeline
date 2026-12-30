from datetime import date, timedelta

from pipeline import backfill, refresh
from pipeline.extract import DAILY_VARIABLES
from pipeline.load import upsert_raw


def rows(start, end, value):
    days = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    return [{"city": "Delhi", "date": d.isoformat(), **dict.fromkeys(DAILY_VARIABLES, value)} for d in days]


def test_reloads_recent_days_and_fills_older_gaps(monkeypatch, tmp_path):
    path = tmp_path / "weather.parquet"
    requests = []

    def fake_fetch(city, start, end):
        requests.append((start, end))
        return rows(start, end, 2.0)

    for module in (backfill, refresh):
        monkeypatch.setattr(module, "load_cities", lambda: [{"city": "Delhi"}])
        monkeypatch.setattr(module, "fetch_daily_weather", fake_fetch)
    monkeypatch.setattr(backfill, "START_DATE", date(2026, 11, 1))
    # Saved up to 10 November, then no runs until 30 November.
    upsert_raw(rows(date(2026, 11, 1), date(2026, 11, 10), 1.0), path)

    refresh.refresh(date(2026, 11, 30), path)

    assert requests == [
        (date(2026, 11, 16), date(2026, 11, 29)),
        (date(2026, 11, 11), date(2026, 11, 15)),
    ]
    assert backfill.missing_days("Delhi", date(2026, 11, 29), path) == []
