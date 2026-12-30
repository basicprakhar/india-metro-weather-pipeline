"""Daily refresh. Run with: python -m pipeline.refresh"""

from datetime import date, timedelta

from pipeline.backfill import DELAY_DAYS, backfill
from pipeline.extract import fetch_daily_weather, load_cities
from pipeline.load import RAW_FILE, upsert_raw

# ERA5 is about 6 days late, so 14 days gives about 8 days of data that may have been corrected.
RELOAD_DAYS = 14


def refresh(today, path=RAW_FILE):
    for city in load_cities():
        rows = fetch_daily_weather(city, today - timedelta(days=RELOAD_DAYS), today - timedelta(days=1))
        upsert_raw(rows, path)
    # Fills older gaps after missed runs, and loads all history for a newly added city.
    backfill(today - timedelta(days=DELAY_DAYS), path)


if __name__ == "__main__":
    refresh(date.today())
