from datetime import date

import duckdb
import pytest

from pipeline.extract import DAILY_VARIABLES
from pipeline.load import upsert_raw


def row(city, day, value):
    return {"city": city, "date": day, **dict.fromkeys(DAILY_VARIABLES, value)}


def read(path):
    return duckdb.sql(
        f"SELECT city, date, temperature_2m_max FROM read_parquet('{path.as_posix()}') ORDER BY city, date"
    ).fetchall()


@pytest.fixture
def path(tmp_path):
    return tmp_path / "raw" / "weather.parquet"


def test_loading_the_same_day_twice_keeps_one_row(path):
    upsert_raw([row("Delhi", "2026-12-01", 20.0)], path)
    upsert_raw([row("Delhi", "2026-12-01", 20.0)], path)
    assert read(path) == [("Delhi", date(2026, 12, 1), 20.0)]


def test_new_values_replace_old_and_other_rows_stay(path):
    upsert_raw([row("Delhi", "2026-12-01", 20.0), row("Delhi", "2026-12-02", 21.0)], path)
    upsert_raw([row("Delhi", "2026-12-02", 25.0), row("Agra", "2026-12-02", 19.0)], path)
    assert read(path) == [
        ("Agra", date(2026, 12, 2), 19.0),
        ("Delhi", date(2026, 12, 1), 20.0),
        ("Delhi", date(2026, 12, 2), 25.0),
    ]


def test_days_without_data_are_skipped_and_never_erase_data(path):
    upsert_raw([row("Delhi", "2026-12-01", 20.0)], path)
    upsert_raw([row("Delhi", "2026-12-01", None), row("Delhi", "2026-12-02", None)], path)
    assert read(path) == [("Delhi", date(2026, 12, 1), 20.0)]


def test_partly_missing_day_is_kept(path):
    upsert_raw([row("Delhi", "2026-12-01", 20.0) | {"temperature_2m_max": None}], path)
    assert read(path) == [("Delhi", date(2026, 12, 1), None)]


def test_failed_load_leaves_existing_file_untouched(path):
    upsert_raw([row("Delhi", "2026-12-01", 20.0)], path)
    with pytest.raises(duckdb.Error):
        upsert_raw([row("Delhi", "not a date", 25.0)], path)
    assert read(path) == [("Delhi", date(2026, 12, 1), 20.0)]
