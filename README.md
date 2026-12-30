# India Metro Weather Pipeline

How have heat and rainfall changed in 14 Indian cities since 1991, and where are extreme days increasing?

This project collects daily weather since 1991, models it with SQL, tests it, and shows it on a public dashboard. It refreshes itself every day and costs nothing to run.

**Live dashboard:** [india-metro-weather.streamlit.app](https://india-metro-weather.streamlit.app/)

![Dashboard: difference from normal in 14 cities](docs/latest.jpg)

## What the data shows

Ten-year averages, 1991-2000 compared with 2016-2025:

| City | Night (minimum) | Day (maximum) | Heatwave days per year | Heavy rain days per year | Rain per year (mm) |
| --- | --- | --- | --- | --- | --- |
| Bengaluru | +1.01°C | +0.50°C | 0.0 → 0.0 | 0.0 → 0.0 | 893 → 1,019 |
| Ahmedabad | +0.94°C | +0.03°C | 1.8 → 0.3 | 0.9 → 1.6 | 515 → 801 |
| Pune | +0.91°C | +0.83°C | 0.1 → 0.0 | 1.3 → 1.6 | 1,089 → 1,429 |
| Gurugram | +0.89°C | +0.32°C | 5.9 → 7.3 | 0.8 → 0.5 | 660 → 715 |
| Mumbai | +0.82°C | +0.65°C | 0.1 → 0.2 | 3.8 → 5.5 | 1,706 → 2,233 |
| Lucknow | +0.82°C | +0.29°C | 4.7 → 4.8 | 0.7 → 0.6 | 898 → 1,019 |
| Noida | +0.81°C | +0.18°C | 6.5 → 6.0 | 0.9 → 0.9 | 694 → 760 |
| Chennai | +0.81°C | +0.38°C | 0.0 → 0.0 | 1.0 → 1.7 | 909 → 1,138 |
| Agra | +0.78°C | +0.16°C | 6.3 → 3.9 | 0.8 → 0.6 | 723 → 759 |
| Kolkata | +0.77°C | +0.68°C | 0.8 → 1.4 | 1.2 → 1.3 | 1,621 → 1,684 |
| Varanasi | +0.75°C | +0.19°C | 4.2 → 3.6 | 0.6 → 0.9 | 868 → 1,090 |
| Mathura | +0.75°C | +0.10°C | 6.8 → 3.2 | 0.5 → 0.5 | 712 → 740 |
| Delhi | +0.59°C | -0.15°C | 7.8 → 3.5 | 0.6 → 0.6 | 696 → 787 |
| Hyderabad | +0.46°C | +0.10°C | 0.8 → 0.0 | 0.3 → 0.7 | 681 → 979 |

- **Nights warmed in all 14 cities**, by 0.5 to 1.0°C. This is the clearest change.
- **Days warmed less.** The average daily maximum rose in 13 cities, and fell slightly in Delhi.
- **Heatwave days show no general increase.** They fell in Delhi, Agra and Mathura and rose a little in Gurugram and Kolkata.
- **Total rain was higher in all 14 cities.** Heavy rain days rose most in Mumbai, from 3.8 to 5.5 per year.

Rain and extreme days vary a lot from year to year, so those trends are weak. A trend is visible, but this data alone does not show its cause.

![Dashboard: average daily minimum in Delhi and Mumbai](docs/compare.jpg)

## How it works

```mermaid
flowchart LR
    api[Open-Meteo API] -->|Python: extract, upsert| raw[(raw Parquet)]
    raw -->|dbt + DuckDB| staging[staging]
    staging --> marts[(marts Parquet)]
    marts --> app[Streamlit dashboard]
```

GitHub Actions runs the whole flow every morning. The Parquet files live on a separate `data` branch, and the dashboard reads them from there. If any dbt test fails, the run stops and the old data stays in place.

| Table | One row per | Content |
| --- | --- | --- |
| `stg_weather_daily` | city and day | Clean names, duplicates removed |
| `dim_city` | city | State, coordinates, coastal or inland |
| `dim_normals` | city and calendar day | 1991-2020 average |
| `fct_weather_daily` | city and day | Weather, difference from normal, extreme day flags |
| `mart_city_yearly` | city and year | Averages, total rain, number of extreme days |

## Extreme day rules

Based on the criteria of the India Meteorological Department (IMD), applied to one city and one day at a time:

- **Heatwave day, inland:** maximum of at least 45°C, or at least 40°C and 4.5°C above normal.
- **Heatwave day, coastal (Mumbai, Chennai):** maximum of at least 37°C and 4.5°C above normal.
- **Heavy rain day:** at least 64.5 mm in one day.

IMD declares an official heatwave only when several stations meet the limits, so these counts are not official heatwave counts.

## Design choices

- **One weather model for all years.** The API's default changes its rainfall source in 2017. For Delhi in 2017 it gives 577 mm, while ERA5 gives 791 mm. Mixing them would look like a change in climate, so this project uses ERA5 for every year.
- **Upsert, not append.** Loading the same day twice keeps one row. The daily run reloads the last 14 days, because recent values can be corrected.
- **Runs repair themselves.** Each run looks for missing days and fetches only those. This also makes the backfill resumable and loads the full history of a newly added city.
- **Safe writes.** A new Parquet file is written completely before it replaces the old one.

## Run it yourself

Needs Python 3.13. These commands are for Windows PowerShell.

```powershell
git clone https://github.com/basicprakhar/india-metro-weather-pipeline.git
cd india-metro-weather-pipeline
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r dashboard/requirements.txt
pytest
```

Load the history. It takes about 1.5 hours because of the API's free limits, and it can be stopped and started again:

```powershell
python -m pipeline.backfill
```

Build and test the tables, from the `dbt` folder:

```powershell
cd dbt
dbt build
```

Start the dashboard from the main folder. It shows the published data unless `WEATHER_DATA` points to a local folder:

```powershell
cd ..
$env:WEATHER_DATA = "data"
streamlit run dashboard/app.py
```

To add a city, add one line to `config/cities.csv`.

## Limits of the data

- ERA5 is a weather model (reanalysis), not station readings. Each value covers an area of roughly 25 km, so local peaks are smoothed and extreme days can be undercounted.
- Summer maximums are too low compared with weather stations. In NOAA station records for 2015, 2019 and 2024, the average daily maximum in May and June was 0.7 to 3.4°C higher than ERA5 at two Delhi stations. In Agra it was 0.8 to 1.8°C higher in 2015 and 2019 (too few station days in 2024). In December and January the difference was about 2°C or less, in either direction. Real heatwave days are therefore probably more frequent than shown here.
- Data arrives about 6 days late.
- A day here runs from midnight to midnight. IMD measures daily rain from 8:30 AM to 8:30 AM.

## Credits

Weather data by [Open-Meteo](https://open-meteo.com/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), based on ERA5 from the Copernicus Climate Change Service. Station records for the comparison come from the NOAA Global Summary of the Day.
