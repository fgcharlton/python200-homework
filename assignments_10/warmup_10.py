# Part 1: Warmup

# --- ML vs. LLM in Pipelines ---

# Q1
# In a comment block, explain the difference between what the ML classifier produces and what the LLM produces in this week's pipeline. 
# Why does each tool do what it does? What would go wrong if you tried to swap them — using the LLM to make the binary good/skip prediction 
# and the ML model to write the recommendation?
"""
For this week's pipeline, the ML model contains the weather classifier: four numeric features, a binary output, trained, and evaluated
on labeled data. There is no need for the LLM on this classification because the ML model is faster, cheaper, and more reproducible.
LLMs are the wrong tool when the task has a correct answer code can compute reliably (like with arithmetic, date parsing) or classifying records
with a well-labeled training set and structured numeric features (which is where ML models come in). 

However, the ML model cannot explain a prediction in plain language. For example, it cannot say "good running conditions -- mild temperatures
and no rain, though winds will pick up this afternoon." That requires language generation, which is exactly what LLMs do well. LLMs add the most
value to tasks that tend to involve language that is too variable or ambiguous for rule-based code to handle reliably. This can be done through
natural-language generation (which is done in this week's lesson), text classification, or field extraction and normalization. 
"""

# Q2
# For each task below, write one sentence in a comment block stating whether you would use a trained ML model, an LLM, or deterministic code, and why:
# Converting a date string like "2023-07-04" to day-of-week
"""Date parsing belongs to deterministic code since it is a task that has a correct answer that code can compute reliably."""

# Classifying a job posting as "entry-level", "mid-level", or "senior" based on freeform text
"""Classifying a job posting belongs to LLMs (specifically text classification) because it is a task that requires reading comprehension and judgement."""

# Predicting customer churn given 15 numeric features and a labeled training dataset
"""Predicting customer churn given features and labeled training data belongs to ML models because it is a task that has a well-labeled training set and structured
numeric feature."""

# Normalizing inconsistent city names ("NYC", "New York City", "New York, NY") to a canonical form
"""Normalizing inconsistent city name belongs to LLMS (specifically field extraction and normalization) because it is a task that has irregular input."""

# Summing a column of revenue figures
"""Summing a column of revenue figures belongs to deterministic code because the task has a correct answer that code can compute reliably."""

# Q3
# In a comment block, answer: what is incremental processing, and why is it important for this pipeline? What would happen — in terms of cost and data 
# correctness — if the transform script re-processed all 365 records every time it ran?
"""
Incremental processing allows the pipeline to advance forward without doing completed work. For example, with the weather pipeline in the first run all 365 records
will be classified. But, on subsequent runs, only the records not yet in the final table, weather_enriched, will be processed. If dates are already within weather_enriched,
there is no reason to re-run inference on records already processed. Also, if something went wrong with the LLM step in a run, it allows you to re-run only the enrichment without
re-running the classifier. This cann allow for better data because there are no duplicates being produced. Overall, not re-running already processed data, allows for a more efficient,
cheaper pipeline.
"""

# --- Prompt Design --- 
# Q1
# The lesson prompt asks the LLM for exactly one sentence. Write an alternative system prompt that asks for a two-sentence recommendation where the first 
# sentence states the prediction and the second sentence explains the reasoning. In a comment, describe: what would you need to change in the validation 
# logic to accommodate two sentences instead of one?
SYSTEM_PROMPT = (
    "You are writing a two-sentence running recommendation for a daily weather summary app. The first sentence must state the running recommendation, while "
    "the second sentence must explain the reasoning for the running recommendation (referencing the specific conditions or the model's confidence). "
    "You will receive weather conditions for a single day and a machine learning prediction "
    "about whether the day is good for running. "
    "Write exactly two sentences — direct, practical, and specific to the conditions. "
    "The second sentence should contain a concrete reason, not a restatement of the first. "
    "Do not use bullet points, headers, or phrases like 'Based on the data'."
)

"""
Currently, the validate_summary method allows one to two sentence (if len(sentences) > 2), so that would need to be changed to allow for exactly two sentences
(if len(sentences) != 2).
"""


# Q2
# Write a function call_with_retry(client, messages, max_retries=3) that calls client.chat.completions.create() and retries up to max_retries times on any 
# exception, with a 2-second wait between attempts. On final failure, return None. In a comment, describe when you would use this in a production pipeline.
import time

def call_with_retry(client, messages, max_retries=3):
    for n in range(max_retries):
        try:
            response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            max_tokens=100,
            )
            summary = response.choices[0].message.content.strip()
            return summary

        except Exception as e:
            if n < max_retries - 1:
                time.sleep(2)
    return None

"""
This method would be used in a pipeline when an API call fails for a reason that can resolve itself, such as a overloaded server,
ot network drop. In a batch job that enriches hundereds of records, one fail shouldn't throw away the whole run. This method
allows for a couple of retries after a short pause. 

This method should not be used in a pipeline when an API cal faills for a reason that won't resolve itself, such as a bad key or failing
prompt. This will cause the model to spend extra segements and triple the cost because of the same error. 
"""