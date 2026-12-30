"""Fetch daily weather for one city from the Open-Meteo Archive API."""

import csv
import json
import time
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

CITIES_FILE = Path(__file__).parent.parent / "config" / "cities.csv"
API_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY_VARIABLES = [
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "precipitation_sum",
    "wind_speed_10m_max",
]

# The free tier allows 5,000 calls per hour, and a long date range counts as many calls.
# shortcut: the 10,000 per day limit is not tracked. The full backfill needs about 6,600
# calls, track it if the city list grows past 20.
SECONDS_PER_CALL = 3600 / 5000
# Together longer than the API's one-minute limit window.
RETRY_WAITS = [5, 20, 60]


def load_cities():
    with open(CITIES_FILE, newline="", encoding="utf-8") as file:
        return [
            {
                "city": row["city"],
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
            }
            for row in csv.DictReader(file)
        ]


def fetch_daily_weather(city, start_date, end_date):
    """Return one dict per day, both dates included. Values can be None for recent days."""
    query = urlencode(
        {
            "latitude": city["latitude"],
            "longitude": city["longitude"],
            "start_date": start_date,
            "end_date": end_date,
            "daily": ",".join(DAILY_VARIABLES),
            "timezone": "Asia/Kolkata",
            # The default mixes sources over time, which would show up as a false trend.
            "models": "era5",
        }
    )
    daily = _get_json(f"{API_URL}?{query}")["daily"]
    columns = [daily["time"], *(daily[name] for name in DAILY_VARIABLES)]
    return [
        {"city": city["city"], **dict(zip(["date", *DAILY_VARIABLES], values))}
        for values in zip(*columns, strict=True)
    ]


def _get_json(url):
    for wait in [*RETRY_WAITS, None]:
        try:
            with urlopen(url, timeout=30) as response:
                body = json.load(response)
                calls_used = float(response.headers.get("X-RateLimit-Cost", 1))
            time.sleep(calls_used * SECONDS_PER_CALL)
            return body
        except HTTPError as error:
            if error.code != 429 and error.code < 500:
                raise ValueError(f"Open-Meteo rejected the request: {error.read().decode()}") from error
            if wait is None:
                raise
        except (OSError, HTTPException):  # no connection, timeout, dropped response
            if wait is None:
                raise
        time.sleep(wait)
