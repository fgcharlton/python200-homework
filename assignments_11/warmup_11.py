# Part 1: Warmup

# --- Prefect Orchestration ---
# Q1
# What is the difference between a @task and a @flow in Prefect? You have a helper function that converts a temperature from Celsius to Fahrenheit
# — a pure, in-memory calculation with no I/O. Would you decorate it with @task? Why or why not?
"""
A task is a single, focused unit of work, like loading data, calling an API, or writing to a databse. A flow is the orchestrator that calls tasks
in order and manages the whole run.

Yes, I would decorate the helper function that converts a temperature from Celsius to Fahrenheit. In a local script, if something goes wrong then
you can simply re-run the script. However, in a cloud ETL pipeline, the stakes are different. Failures are not only just inconvient, but they waste
money, leave incomplete data, and may not be obvious unless you are watching the logs carefully. Prefect (and wrapping it in @task) would allow for
observability (knowing what ran, what failed, and why), which matters much more in a cloud pipeline than in a local script. 
"""

# Q2
# Write just the decorator line for a task named call_api that retries up to 3 times with a 30-second delay between attempts.
from prefect import task 

@task(retries=2, retry_delay_seconds=30)
def call_api(url: str) -> list:
    ...

# Q3
# You run your pipeline and the Prefect UI shows: extract is Completed, load_raw is Completed, transform is Failed, load_enriched never ran. In a
# comment block, describe: where in the UI do you look to understand what went wrong, and what specific information would you expect to find there?
"""
I would open http://localhost:420 and click into the etl-pipeline run. I would then click into the transform task since that has a status indicator
of "Failed". This is why load_enriched never ran, so once transform is fixed (and assuming there is nothing wrong with load_enriched) the pipeline
should complete all tasks. In the Logs tab I should be able to see everything that Prefect captured during the run, such as print()
outputs in the transform task.
"""

# --- Productions Patterns ---
# Q1
# Explain what raise_for_status() does and why it is better than writing if response.status_code != 200: print("error") in a pipeline task. What happens
# to downstream tasks in each case when the API returns a 500 error?
"""
With the response.status_code != 200: print("error"), if the API returns a 404 or 500, the pipeline will continue with an empty or malform response. This
can lead to corrupted data downstream, mileading results, or a pipeline that appears successful even though the data is wrong.  With raise_for_status(),
the exception passes immediately by Prefect marking the task as 'Failed', the error appearing in the logs, and stopping downstream tasks from running. So,
if the API returns a 404 or 500, bad data never gets written using the raise_for_status(). 
"""

# Q2
# Your load_raw task uses upsert with on_conflict="date" instead of insert. The pipeline crashes halfway through the transform step. You fix the bug and
# re-run from the beginning. In a comment block, explain: what does upsert protect you from in this scenario, and what would happen if you had used plain
# insert instead?
"""
Using upsert with on_conflict="date" for the load_raw task makes the pipeline idempotent, meaning that re-running the pipeline does not duplicate rows. 
This is important because pipelines are frequently re-run due to retries, bugs, partial failures, or infrastructure outages. When the pipeline is re-run,
the load task simply updates existing rows in place rather than failing or duplicating them. This allows the database to always end up in a consistent state
regardless of how many times the load runs. 
"""

# Q3
# Write a task stub — just the function signature, decorator, and a single log line — that uses get_run_logger() to log an INFO message saying how many
# enrichment records were upserted. The function should accept enrichment_records (a list) as its argument.
from prefect.logging import get_run_logger

@task
def load_enriched(enrichment_records: list) -> None:
    logger = get_run_logger()
    logger.info(f"Upserting {len(enrichment_records)} enrichment records.")

# Q4
# Explain how the incremental processing check in the transform task contributes to idempotency. If you removed it and the pipeline ran the ML and LLM
# steps on all 365 records every time, what would be the practical consequences (in terms of cost, time, and data correctness)?
"""
If the pipeline crashes during the LLM enrichment step after processing 200 of 365 records, re-running picks up from record 201, not from the beginning.
The 200 already-written records in the table are detected and skipped. This matters for LLM calls because re-processing records that have already been paid
for is a waste. It is also a waste of time to re-process records that have already been processed, which can be particularly time consuming on larger pipelines. 
Finally, this contributes to data correctness because duplicate records aren't being created, allowing for cleaner, more accurate data. 
"""