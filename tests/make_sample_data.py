"""Write made-up weather for every city, so CI can run dbt without calling the API.

Run with: python -m tests.make_sample_data
"""

import math
import sys
from datetime import date, timedelta

from pipeline.extract import load_cities
from pipeline.load import RAW_FILE, upsert_raw


def sample_rows(end_date=date(2021, 12, 31)):
    start = date(1991, 1, 1)
    for city in load_cities():
        for n in range((end_date - start).days + 1):
            day = start + timedelta(days=n)
            # Hot in May, cold in January, plus a small repeating wobble.
            mean = 26 - 9 * math.cos(2 * math.pi * (day.timetuple().tm_yday - 20) / 365) + n % 7
            yield {
                "city": city["city"],
                "date": day.isoformat(),
                "temperature_2m_max": mean + 6,
                "temperature_2m_min": mean - 6,
                "temperature_2m_mean": mean,
                "precipitation_sum": 70.0 if n % 97 == 0 else 0.0,
                "wind_speed_10m_max": 10.0,
            }


if __name__ == "__main__":
    if RAW_FILE.exists():
        sys.exit(f"{RAW_FILE} already exists. Not mixing made-up data into it.")
    upsert_raw(sample_rows())
