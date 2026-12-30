-- One row per city and calendar day. 29 February is averaged over leap years only.
select
    city,
    strftime(weather_date, '%m-%d') as month_day,
    avg(max_temp_c) as normal_max_temp_c,
    avg(min_temp_c) as normal_min_temp_c,
    avg(mean_temp_c) as normal_mean_temp_c,
    avg(rain_mm) as normal_rain_mm
from {{ ref('stg_weather_daily') }}
where year(weather_date) between 1991 and 2020
group by city, month_day
