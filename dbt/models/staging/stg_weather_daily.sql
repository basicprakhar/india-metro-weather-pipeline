select
    city,
    date as weather_date,
    temperature_2m_max as max_temp_c,
    temperature_2m_min as min_temp_c,
    temperature_2m_mean as mean_temp_c,
    precipitation_sum as rain_mm,
    wind_speed_10m_max as max_wind_kmh,
    loaded_at
from {{ source('raw', 'weather_daily') }}
qualify row_number() over (partition by city, date order by loaded_at desc) = 1
