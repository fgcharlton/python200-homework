-- SQL Summary Report

-- Raw table summary. 
-- Write one query that returns the total number of rows in weather_raw and the most recent loaded_at timestamp.
SELECT COUNT(*) as total_rows,
       MAX(loaded_at) as most_recent
FROM weather_raw;

-- Results
--  total_rows      most_recent
--  365             2026-11-29 19:18:01.875434+00

-- Enriched table summary. 
-- Write one query that returns three values from weather_enriched: the total number of rows, the most recent enriched_at
-- timestamp, and the percentage of days that are good for running. Round the percentage to one decimal place.
SELECT COUNT(*) as total_rows,
       MAX(enriched_at) as most_recent,
       ROUND(SUM(CASE WHEN good_for_running THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as good_percent
FROM weather_enriched;

-- Results
--  total_rows      most_recent                     good_percent
--  365             2026-11-29 20:07:49.478687+..   55.9

-- Look at the most recent loaded_at and enriched_at timestamps. Are they from the pipeline run you just finished?
-- No the timestamps are not from the most recent run. This is because we built the pipeline to be idempotent, meaning
-- running it multiple times will produce the same result as running it once. So, when the pipeline was ran the first time,
-- it inserted all 365 dates enriched with the timestamp being loaded by DEFAULT now(),
-- The transform task in this pipeline skips any data that has already been enriched by looking at the "date" field.
-- Since all data has been enriched at this point, no data was transformed during the pipeline run. 

-- Is your percentage of good days for running what you expected for your city? Explain your answer in one or two sentences.
-- Yes, I would say that ~56% of days seems accurate for Greensboro, NC. We have a pretty mild climate in the city, so there
-- are a lot of days that have good temperature, minimal wind, and minimal rain.