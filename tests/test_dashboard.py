from datetime import date

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture(autouse=True)
def sample_data(tmp_path, monkeypatch):
    daily = pd.DataFrame(
        {
            "city": ["Delhi", "Mumbai"],
            "weather_date": [date(2026, 12, 24)] * 2,
            "max_temp_c": [23.0, 31.0],
            "min_temp_c": [9.0, 20.0],
            "max_temp_diff_c": [1.5, -0.5],
            "rain_mm": [0.0, 2.0],
        }
    )
    yearly = pd.DataFrame(
        {
            "city": ["Delhi", "Delhi", "Mumbai", "Mumbai"],
            "year": [2025, 2026] * 2,
            "is_complete_year": [True, False] * 2,
            **dict.fromkeys(
                ["avg_max_temp_c", "avg_min_temp_c", "avg_mean_temp_c", "total_rain_mm", "heatwave_days", "heavy_rain_days"],
                1.0,
            ),
        }
    )
    daily.to_parquet(tmp_path / "fct_weather_daily.parquet")
    yearly.to_parquet(tmp_path / "mart_city_yearly.parquet")
    monkeypatch.setenv("WEATHER_DATA", str(tmp_path))


def run(page):
    script = f"import importlib, dashboard.app as app; importlib.reload(app); app.load.clear(); app.{page}()"
    result = AppTest.from_string(script, default_timeout=30).run()
    assert not result.exception
    return result


def test_missing_data_shows_a_plain_message(monkeypatch, tmp_path):
    monkeypatch.setenv("WEATHER_DATA", str(tmp_path / "nothing"))
    page = run("main")
    assert page.error[0].value == "Data is not available right now. Please try again later."


def test_latest_page_shows_newest_day():
    page = run("latest")
    assert "24 December 2026" in page.markdown[0].value
    assert list(page.dataframe[0].value["city"]) == ["Delhi", "Mumbai"]


def test_trend_page_leaves_out_incomplete_year():
    page = run("trend")
    assert list(page.dataframe[0].value["year"]) == [2025]


def test_compare_page_needs_two_cities():
    page = run("compare")
    assert set(page.dataframe[0].value["city"]) == {"Delhi", "Mumbai"}
    page.multiselect[0].set_value(["Delhi"]).run()
    assert not page.exception
    assert page.info[0].value == "Choose at least two cities."
