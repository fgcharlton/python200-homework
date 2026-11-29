-- Step 6: Verify SQL

-- Dates with no enrichment
-- Write one query that returns every date in weather_raw that has no matching row in weather_enriched. 
-- Use a LEFT JOIN on date and WHERE ... IS NULL. Sort the results by date.
SELECT r.date
FROM weather_raw as r
LEFT JOIN weather_enriched as e
ON r.date = e.date
WHERE e.date IS NULL
ORDER BY r.date

-- Before you run transform_10.py for the first time. Paste the number of rows the query returned,
-- and the first and last date.
-- 365 rows queried
-- First date: 2023-01-01
-- Last date: 2023-12-31

-- After your transform finishes. Paste the result again.

-- Good vs. not good. Write one query that counts how many days in weather_enriched are good for 
-- running and how many are not. Use GROUP BY good_for_running.
SELECT good_for_running,
       COUNT(*) as day_count
FROM weather_enriched
GROUP BY good_for_running
ORDER BY good_for_running