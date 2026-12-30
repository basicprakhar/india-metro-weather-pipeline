"""Weather dashboard. Run with: streamlit run dashboard/app.py"""

import os

import altair as alt
import pandas as pd
import streamlit as st

DATA = os.environ.get(
    "WEATHER_DATA",
    "https://raw.githubusercontent.com/basicprakhar/india-metro-weather-pipeline/data",
)
# Colorblind-safe in this order, for up to four lines.
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
BLUE, ORANGE = COLORS[:2]
METRICS = {
    "Average daily maximum (°C)": "avg_max_temp_c",
    "Average daily minimum (°C)": "avg_min_temp_c",
    "Average temperature (°C)": "avg_mean_temp_c",
    "Total rain (mm)": "total_rain_mm",
    "Heatwave days": "heatwave_days",
    "Heavy rain days": "heavy_rain_days",
}


@st.cache_data(ttl="10m")
def load(table):
    return pd.read_parquet(f"{DATA}/{table}.parquet")


def complete_years():
    """The current year is left out, because part of a year cannot be compared with full years."""
    yearly = load("mart_city_yearly")
    return yearly[yearly["is_complete_year"]].sort_values(["city", "year"])


def year_axis():
    return alt.X("year:Q", title=None, axis=alt.Axis(format="d", grid=False), scale=alt.Scale(nice=False, padding=10))


def latest():
    daily = load("fct_weather_daily")
    day = daily["weather_date"].max()
    today = daily[daily["weather_date"] == day].copy()
    today["normal_max_temp_c"] = today["max_temp_c"] - today["max_temp_diff_c"]

    st.title("Latest day")
    st.write(
        f"**{pd.Timestamp(day):%d %B %Y}** is the newest day available. "
        "The source publishes data about 6 days late."
    )
    st.subheader("Maximum temperature compared with normal (°C)")
    st.altair_chart(
        alt.Chart(today)
        .mark_bar(size=14, cornerRadiusEnd=4)
        .encode(
            x=alt.X("max_temp_diff_c:Q", title="Below normal  |  Above normal"),
            y=alt.Y("city:N", title=None, sort="-x"),
            color=alt.condition("datum.max_temp_diff_c > 0", alt.value(ORANGE), alt.value(BLUE)),
            tooltip=[
                alt.Tooltip("city", title="City"),
                alt.Tooltip("max_temp_c", title="Maximum (°C)", format=".1f"),
                alt.Tooltip("normal_max_temp_c", title="Normal (°C)", format=".1f"),
                alt.Tooltip("max_temp_diff_c", title="Difference (°C)", format="+.1f"),
            ],
        )
    )
    st.dataframe(
        today.sort_values("max_temp_diff_c", ascending=False)[
            ["city", "max_temp_c", "normal_max_temp_c", "max_temp_diff_c", "min_temp_c", "rain_mm"]
        ],
        hide_index=True,
        column_config={
            "city": "City",
            "max_temp_c": st.column_config.NumberColumn("Maximum (°C)", format="%.1f"),
            "normal_max_temp_c": st.column_config.NumberColumn("Normal maximum (°C)", format="%.1f"),
            "max_temp_diff_c": st.column_config.NumberColumn("Difference (°C)", format="%+.1f"),
            "min_temp_c": st.column_config.NumberColumn("Minimum (°C)", format="%.1f"),
            "rain_mm": st.column_config.NumberColumn("Rain (mm)", format="%.1f"),
        },
    )
    st.caption("Normal is the 1991-2020 average for the same calendar day.")


def trend():
    yearly = complete_years()
    st.title("Trend since 1991")
    city = st.selectbox("City", sorted(yearly["city"].unique()))
    rows = yearly[yearly["city"] == city]

    for title, column in METRICS.items():
        st.subheader(title)
        is_temperature = column.endswith("temp_c")
        chart = alt.Chart(rows).encode(
            x=year_axis(),
            y=alt.Y(f"{column}:Q", title=None, scale=alt.Scale(zero=not is_temperature)),
            tooltip=[alt.Tooltip("year", title="Year"), alt.Tooltip(column, title=title, format=".1f")],
        )
        if is_temperature:
            st.altair_chart(chart.mark_line(color=BLUE, point=alt.OverlayMarkDef(size=50, color=BLUE)))
        else:
            st.altair_chart(chart.mark_bar(color=BLUE, size=10, cornerRadiusEnd=4))

    show_table(rows)


def compare():
    yearly = complete_years()
    st.title("Compare cities")
    cities = st.multiselect(
        "Cities (up to 4)", sorted(yearly["city"].unique()), default=["Delhi", "Mumbai"], max_selections=len(COLORS)
    )
    title = st.selectbox("Measure", list(METRICS))
    if len(cities) < 2:
        st.info("Choose at least two cities.")
        return

    column = METRICS[title]
    rows = yearly[yearly["city"].isin(cities)]
    st.altair_chart(
        alt.Chart(rows)
        .mark_line(point=alt.OverlayMarkDef(size=50))
        .encode(
            x=year_axis(),
            y=alt.Y(f"{column}:Q", title=None, scale=alt.Scale(zero=not column.endswith("temp_c"))),
            color=alt.Color(
                "city:N",
                title=None,
                scale=alt.Scale(domain=cities, range=COLORS[: len(cities)]),
                legend=alt.Legend(orient="top"),
            ),
            tooltip=[
                alt.Tooltip("city", title="City"),
                alt.Tooltip("year", title="Year"),
                alt.Tooltip(column, title=title, format=".1f"),
            ],
        )
    )
    show_table(rows)


def show_table(rows):
    with st.expander("Show the numbers"):
        st.dataframe(
            rows[["city", "year", *METRICS.values()]],
            hide_index=True,
            column_config={
                "city": "City",
                "year": st.column_config.NumberColumn("Year", format="%d"),
                **{
                    column: st.column_config.NumberColumn(title, format="%d" if column.endswith("days") else "%.1f")
                    for title, column in METRICS.items()
                },
            },
        )
    st.caption(
        "Heatwave day: at least 40°C (37°C in Mumbai and Chennai) and 4.5°C above normal, or 45°C inland. "
        "Heavy rain day: at least 64.5 mm. Only complete years are shown."
    )


def main():
    st.set_page_config(page_title="India Metro Weather", page_icon=":material/thermostat:")
    page = st.navigation(
        [st.Page(latest, title="Latest", default=True), st.Page(trend, title="Trend"), st.Page(compare, title="Compare")],
        position="top",
    )
    try:
        page.run()
    except OSError:  # includes HTTP errors from GitHub
        st.error("Data is not available right now. Please try again later.")
    st.divider()
    st.caption(
        "Data: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0), based on ERA5 from the Copernicus Climate Change "
        "Service. These are weather model values for an area, not weather station readings."
    )


if __name__ == "__main__":
    main()
