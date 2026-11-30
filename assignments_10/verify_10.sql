-- Step 6: Verify SQL

-- Dates with no enrichment
-- Write one query that returns every date in weather_raw that has no matching row in weather_enriched. 
-- Use a LEFT JOIN on date and WHERE ... IS NULL. Sort the results by date.
SELECT r.date
FROM weather_raw as r
LEFT JOIN weather_enriched as e
ON r.date = e.date
WHERE e.date IS NULL
ORDER BY r.date;

-- Before you run transform_10.py for the first time. Paste the number of rows the query returned,
-- and the first and last date.
-- 365 rows queried
-- First date: 2023-01-01
-- Last date: 2023-12-31

-- After your transform finishes. Paste the result again.
-- 0 rows queried (all rows have been transformed)
-- First date: No rows
-- Last date: No rows 

-- Good vs. not good. Write one query that counts how many days in weather_enriched are good for 
-- running and how many are not. Use GROUP BY good_for_running.
SELECT good_for_running,
       COUNT(*) as day_count
FROM weather_enriched
GROUP BY good_for_running
ORDER BY good_for_running;

-- How did the result of Query 1 change between the two runs? What does that tell you about the incremental processing in Step 1?
-- The first Query 1 run displayed 365 rows, however, the second row displayed 0 rows. This is because the data was transformed in between the two rows.
-- With incremental processing, these rows will not need to be re-run because the inference is already run for those 365 rows. 

-- Does the result of Query 2 match the good-day count your Python code printed in Step 5?
-- Yes, Query 2 found 204 days that were good for running, which is consistent with the Python code.