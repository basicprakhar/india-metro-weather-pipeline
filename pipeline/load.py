"""Save daily weather rows to the raw Parquet file, one row per city and day."""

import os
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from pipeline.extract import DAILY_VARIABLES

RAW_FILE = Path(__file__).parent.parent / "data" / "raw" / "weather_daily.parquet"


def upsert_raw(rows, path=RAW_FILE):
    """Add new city-days and replace existing ones. Days without any data yet are skipped."""
    rows = [row for row in rows if any(row[name] is not None for name in DAILY_VARIABLES)]
    if not rows:
        return

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(".tmp")
    columns = ["city", "date", *DAILY_VARIABLES]
    loaded_at = datetime.now(timezone.utc).replace(tzinfo=None)  # stored as UTC

    with duckdb.connect() as db:
        db.execute(
            f"""
            CREATE TABLE new_rows (
                city VARCHAR,
                date DATE,
                {", ".join(f"{name} DOUBLE" for name in DAILY_VARIABLES)},
                loaded_at TIMESTAMP,
                PRIMARY KEY (city, date)
            )
            """
        )
        db.execute(
            f"INSERT INTO new_rows SELECT {', '.join('unnest(?)' for _ in columns)}, ?",
            [*([row[name] for row in rows] for name in columns), loaded_at],
        )
        query = "SELECT * FROM new_rows"
        if path.exists():
            db.read_parquet(str(path)).create_view("old_rows")
            query += " UNION ALL BY NAME SELECT * FROM old_rows ANTI JOIN new_rows USING (city, date)"
        db.sql(f"{query} ORDER BY city, date").write_parquet(str(temp_path))

    # Swap only after a complete write, so a crash cannot damage the existing file.
    os.replace(temp_path, path)
