-- Daily averages and limit breaches, worked out twice: with the file's times read as
-- Indian time (right), and with the UTC label trusted, which moves every reading 5.5 hours.
WITH readings AS (
    SELECT station, pm10, pm25, ts AS right_time, ts + to_minutes($minutes) AS wrong_time
    FROM read_parquet($path)
),
right_days AS (
    SELECT station, CAST(right_time AS DATE) AS day,
           avg(pm10) AS pm10, count(pm10) AS pm10_n, avg(pm25) AS pm25, count(pm25) AS pm25_n
    FROM readings GROUP BY ALL
),
wrong_days AS (
    SELECT station, CAST(wrong_time AS DATE) AS day,
           avg(pm10) AS pm10, count(pm10) AS pm10_n, avg(pm25) AS pm25, count(pm25) AS pm25_n
    FROM readings GROUP BY ALL
)
SELECT r.station, r.day,
       CASE WHEN r.pm10_n >= $needs THEN round(r.pm10, 1) END AS pm10,
       CASE WHEN r.pm25_n >= $needs THEN round(r.pm25, 1) END AS pm25,
       r.pm10_n AS pm10_readings, r.pm25_n AS pm25_readings,
       CASE WHEN r.pm10_n >= $needs THEN r.pm10 > $pm10_limit END AS pm10_over,
       CASE WHEN r.pm25_n >= $needs THEN r.pm25 > $pm25_limit END AS pm25_over,
       CASE WHEN w.pm10_n >= $needs THEN w.pm10 > $pm10_limit END AS pm10_over_wrong_clock,
       CASE WHEN w.pm25_n >= $needs THEN w.pm25 > $pm25_limit END AS pm25_over_wrong_clock
FROM right_days r LEFT JOIN wrong_days w USING (station, day)
ORDER BY r.station, r.day
