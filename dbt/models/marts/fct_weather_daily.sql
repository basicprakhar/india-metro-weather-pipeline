-- Heatwave and heavy rain limits are IMD's published criteria.
with weather as (
    select
        w.*,
        c.is_coastal,
        w.max_temp_c - n.normal_max_temp_c as max_temp_diff_c,
        w.mean_temp_c - n.normal_mean_temp_c as mean_temp_diff_c
    from {{ ref('stg_weather_daily') }} as w
    inner join {{ ref('dim_city') }} as c on w.city = c.city
    left join {{ ref('dim_normals') }} as n
        on w.city = n.city
        and strftime(w.weather_date, '%m-%d') = n.month_day
)

select
    city,
    weather_date,
    max_temp_c,
    min_temp_c,
    mean_temp_c,
    rain_mm,
    max_wind_kmh,
    max_temp_diff_c,
    mean_temp_diff_c,
    case
        when is_coastal then max_temp_c >= 37 and max_temp_diff_c >= 4.5
        else max_temp_c >= 45 or (max_temp_c >= 40 and max_temp_diff_c >= 4.5)
    end as is_heatwave_day,
    rain_mm >= 64.5 as is_heavy_rain_day
from weather
