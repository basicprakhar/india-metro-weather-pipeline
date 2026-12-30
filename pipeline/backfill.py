"""Load all history since 1991. Run with: python -m pipeline.backfill

Safe to stop and run again: only days missing from the raw file are fetched.
"""

import sys
from datetime import date, timedelta
from http.client import HTTPException
from itertools import groupby

import duckdb

from pipeline.extract import fetch_daily_weather, load_cities
from pipeline.load import RAW_FILE, upsert_raw

START_DATE = date(1991, 1, 1)
# ERA5 data arrives about 6 days late. The daily refresh picks up the days after this.
DELAY_DAYS = 7


def missing_days(city_name, end_date, path=RAW_FILE):
    saved = set()
    if path.exists():
        with duckdb.connect() as db:
            query = "SELECT date FROM read_parquet(?) WHERE city = ?"
            saved = {day for (day,) in db.execute(query, [str(path), city_name]).fetchall()}
    all_days = (START_DATE + timedelta(days=n) for n in range((end_date - START_DATE).days + 1))
    return [day for day in all_days if day not in saved]


def backfill(end_date, path=RAW_FILE):
    """Fetch and save one city and year at a time, so a stop loses at most one request."""
    for city in load_cities():
        days_by_year = groupby(missing_days(city["city"], end_date, path), key=lambda day: day.year)
        for year, days in days_by_year:
            days = list(days)
            upsert_raw(fetch_daily_weather(city, days[0], days[-1]), path)
            print(f"{city['city']} {year} done", flush=True)


def main():
    end_date = date.today() - timedelta(days=DELAY_DAYS)
    try:
        backfill(end_date)
    except (OSError, HTTPException, KeyboardInterrupt) as error:
        sys.exit(f"Stopped: {error!r}\nProgress is saved. Run the same command again to continue.")

    gaps = {city["city"]: len(missing_days(city["city"], end_date)) for city in load_cities()}
    if any(gaps.values()):
        sys.exit(f"Missing days per city: {gaps}\nRun the same command again to retry them.")
    print(f"Complete: {len(gaps)} cities, every day from {START_DATE} to {end_date}.")


if __name__ == "__main__":
    main()
