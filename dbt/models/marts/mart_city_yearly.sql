select
    city,
    year(weather_date) as year,
    count(*) as days_with_data,
    -- Filter on this before comparing years: the current year is only partly loaded.
    count(*) = dayofyear(make_date(year(weather_date), 12, 31)) as is_complete_year,
    avg(max_temp_c) as avg_max_temp_c,
    avg(min_temp_c) as avg_min_temp_c,
    avg(mean_temp_c) as avg_mean_temp_c,
    avg(mean_temp_diff_c) as avg_mean_temp_diff_c,
    sum(rain_mm) as total_rain_mm,
    count_if(is_heatwave_day) as heatwave_days,
    count_if(is_heavy_rain_day) as heavy_rain_days
from {{ ref('fct_weather_daily') }}
group by city, year(weather_date)
