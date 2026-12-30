-- Every configured city needs every day from 1991 up to the newest day of any city.
with days as (
    select unnest(generate_series(
        date '1991-01-01',
        (select max(weather_date) from {{ ref('stg_weather_daily') }}),
        interval 1 day
    ))::date as weather_date
)

select c.city, d.weather_date
from {{ ref('dim_city') }} as c
cross join days as d
anti join {{ ref('stg_weather_daily') }} as w
    on c.city = w.city and d.weather_date = w.weather_date
