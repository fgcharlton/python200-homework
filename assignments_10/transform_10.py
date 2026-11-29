# Part 2: Project -- The Double-Transform Pipeline
import os
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client
from openai import OpenAI
from weather_model import WeatherClassifier
from prefect import task, flow

# Step 1: Incremental Read
load_dotenv()
supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))

# Fetch all rows from weather_raw
raw_response = supabase.table("weather_raw").select("*").execute()
raw_rows = raw_response.data

# Fetch all enriched rows from weather_enriched
enriched_response = supabase.table("weather_enriched").select("*").execute()
enriched_rows = enriched_response.data

# How many raw records exist
print(f"Fetched {len(raw_rows)} raw records from weather_raw")

# How many enriched records exist
print(f"Fetched {len(enriched_rows)} enriched records from weather_enriched")

# How many rows need to be processed this run
print(f"{len(raw_rows) - len(enriched_rows)} records to be processed this run")

# Step 2: ML Transform 
openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

classifier = WeatherClassifier("weather_model/models/weather_classifier.pkl")

# Read the weather_raw data to classify
@task
def read_new_records():
    raw_rows = supabase.table("weather_raw").select("*").execute().data
    already_done = {r["date"] for r in supabase.table("weather_enriched").select("date").execute().data}
    return [r for r in raw_rows if r["date"] not in already_done]

# ML Transform
@task
def classify(records):
    predictions = classifier.predict(records)

    return [
        {
            "date":             row["date"],
            "good_for_running": pred.label == "good",
            "confidence":       round(pred.probability, 4),
            "llm_summary":      None,
        }
        for row, pred in zip(records, predictions)
    ]

# Step 3: LLM Transform
@task
def enrich(enrichment_records, raw_records):
    by_date = {r["date"]: r for r in raw_records}

    SYSTEM_PROMPT = (
        "You are writing a one-sentence running recommendation for a daily weather summary app. "
        "You will receive weather conditions for a single day and a machine learning prediction "
        "about whether the day is good for running. "
        "Write exactly one sentence — direct, practical, and specific to the conditions. "
        "Do not use bullet points, headers, or phrases like 'Based on the data'."
    )

    for i, record in enumerate(enrichment_records):
        raw = by_date[record["date"]]
        prediction_text = "good for running" if record["good_for_running"] else "not ideal for running"
        user_message = (
            f"Date: {raw['date']}\n"
            f"High: {raw['temperature_2m_max']}°C, Low: {raw['temperature_2m_min']}°C\n"
            f"Max wind speed: {raw['wind_speed_10m_max']} km/h\n"
            f"Model prediction: {prediction_text} (confidence: {record['confidence']:.0%})"
        )

        try:
            response = openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                max_tokens=100,
            )
            summary = response.choices[0].message.content.strip()
            record["llm_summary"] = summary or "Recommendation unavailable."
        
        except Exception as e:
            print(f"    API error on {record['date']}: {e}")
            record["llm_summary"] = "Recommendation unavailable."

        if (i + 1) % 50 == 0:
            print(f"    Process {i + 1} / {len(enrichment_records)}")

    return enrichment_records

# Step 4: Load
@task
def load(enrichment_records):
    db_response = (
        supabase.table("weather_enriched")
        .upsert(enrichment_records, on_conflict="date")
        .execute()
    )
    return len(db_response.data)


# Step 5: Verify 
# Total number of rows
enriched_response = supabase.table("weather_enriched").select("*").execute()
enriched_rows = enriched_response.data
print(f"Fetched {len(enriched_rows)} enriched records from weather_enriched")

# Five sample rows
sample = supabase.table("weather_enriched").select("*").limit(5).execute()

for row in sample.data:
    print(f"\n{row['date']} | good={row['good_for_running']} | conf={row['confidence']:.2f}")
    print(f"   {row['llm_summary']}")
    print()

# Number of rows classified as good
good_count = (
    supabase.table("weather_enriched")
    .select("date", count="exact")
    .eq("good_for_running", True)
    .execute()
)

print(f"Good-for-running days in weather_enriched: {good_count.count}")

# Do the summaries accurately reflect the weather features and the model's prediction?
"""
Yes, the summaries seem to accurately reflect the weather features and the model's predictions. All printed summaries are for days that aren't good for running.
After reviewing the raw data, they do seem to be poor days for running. 
"""

# Pick one you think is particularly good and one that seems off - what might have caused the weaker one?
"""
The fourth record, on 2023-12-10, seems to be particularly good. The model gives a solid justification for the prediction, "With a high of 17.3°C and wind gusts
up to 18.5 km/h, today is not ideal for running." After reviewing the raw data, it does seem to be a day that is not ideal for running. The model gave proper
insight to make a decision. 
The second record, on 2023-08-04, seems to be weaker. The model doesn't give a solid justification for the prediction, "Given the mild temperatures and low wind
speed, it may seem inviting, but today's conditions are not ideal for running." After reviewing the data, it does seem to be a day that is not ideal for running
due to rain. It would be helpful to state that to give proper insight into why the model decided against running. 
"""

# Step 7: Orchestrate with Prefect 
@flow(log_prints=True)
def double_transform_flow():
    records = read_new_records()

    print(f"Records to process: {len(records)}")

    if not records:
        print("Nothing to do -- all records already enriched.")
        return

    print(f"Processing {len(records)} new records")
    enrichment_records = classify(records)

    # How many days were. classified as good, and what is the confidence range?
    good_days = [r for r in enrichment_records if r["good_for_running"]]
    confidences = [r['confidence'] for r in enrichment_records]
    skip_days = [r for r in enrichment_records if not r["good_for_running"]]

    print(f"Good days: {len(good_days)} ({len(good_days)/len(enrichment_records):.0%})")
    print(f"Skip days: {len(skip_days)}")
    print(f"Confidence range: {min(confidences):.2f} - {max(confidences):.2f}")

    # Show highest confidence and some borderline preedictions
    enrichment_records.sort(key=lambda r: r["confidence"], reverse=True)
    print("\nHighest confidence (good for running):")
    for r in enrichment_records[:3]:
        print(f"    {r['date']}: {r['confidence']:.3f}")

    enrichment_records.sort(key=lambda r: abs(r['confidence'] - 0.5))
    print("\nMost boderline (closest to 0.5 confidence):")
    for r in enrichment_records[:3]:
        print(f"    {r['date']}: {r['confidence']:.3f}")

    enrichment_records = enrich(enrichment_records, records)

    count = load(enrichment_records)

    print(f"Upserted {len(count)} rows into weather_enriched")

if __name__ == "__main__":
    double_transform_flow()

# Step 8: Reflect
# Your ML classifier was trained on one particular city's data (whichever city you chose in Week 3). If you loaded weather for a different city in Week 9 than the
# one your model was trained on, do you expect the classifier's predictions to be accurate? Why or why not?
"""
It depends. If the weather over the course of the year is similar to the data the ML classifier was trained on, the classifier's predictions may be accurate
However, if the weather over the course of the year is different to the data the ML classifier was trained on, the classifer's predictions will likely be inaccurate.
"""

# The LLM recommendations are generated from the model's prediction and the weather features. Does the LLM have any ability to "override" the classifier, or is it
# purely additive? What are the implications of that?
"""
The LLM has no ability to override the classifier. The model's prediction and confidence come from the ML model and written before the LLM is called.

However, the LLM and ML classifier can disagree. The LLM is able to see both the prediction and raw data, so it may write a summary that reads as encouraging while the ML
classifier says otherwise.
"""
# If you ran this pipeline on 50,000 records instead of 365, what would be your main concern: cost, latency, or something else? How would you address it?
"""
Latency would be the main. Each API call takes roughly 0.5 to 2 second. Calling an LLM sequentially for 10,000 records takes two to six hours of wall-clock time. 

At production scale, it would be beneficial to introduce batching, concurrency, or OpenAI's Batch API (processing requesting asynchronously at reduced costs)
"""