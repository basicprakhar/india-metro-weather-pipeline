select *
from {{ ref('stg_weather_daily') }}
where least(max_temp_c, min_temp_c, mean_temp_c) < -10
    or greatest(max_temp_c, min_temp_c, mean_temp_c) > 55
