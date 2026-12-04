# Video Link: https://youtu.be/ywzRua0vTXM

# Part 2: Project -- Full ETL Pipeline

# Setup
import os
import json
import requests
from dotenv import load_dotenv
from supabase import create_client
from openai import OpenAI
from prefect import task, flow
from weather_model import WeatherClassifier

load_dotenv()

supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

with open("weather_model/models/weather_classifier_metadata.json") as f:
    metadata = json.load(f)

LATITUDE = 36.044659
LONGITUDE = -79.766235

FEATURES = metadata["features"]

SYSTEM_PROMPT = (
    "You are writing a one-sentence running recommendation for a daily weather summary app. "
    "You will receive weather conditions for a single day and a machine learning prediction "
    "about whether the day is good for running. "
    "Write exactly one sentence — direct, practical, and specific to the conditions. "
    "Do not use bullet points, headers, or phrases like 'Based on the data'."
)

# Extract Task
@task(retries=2, retry_delay_seconds=10)
def extract() -> list:
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": "2023-01-01",
        "end_date": "2023-12-31",
        "daily": FEATURES,
        "timezone": "America/New_York",
    }
    response = requests.get(url, params=params)
    response.raise_for_status()

    daily = response.json()["daily"]
    records = [
        {
            "date":               daily["time"][i],
            "temperature_2m_max": daily["temperature_2m_max"][i],
            "temperature_2m_min": daily["temperature_2m_min"][i],
            "precipitation_sum":  daily["precipitation_sum"][i],
            "wind_speed_10m_max": daily["wind_speed_10m_max"][i],
        }
        for i in range(len(daily["time"]))
    ]

    print(f"Fetched {len(records)} daily records from Open-Meteo")
    return records

# Load_Raw Task
@task(retries=2, retry_delay_seconds=5)
def load_raw(records: list) -> None:
    response = (
        supabase.table("weather_raw")
        .upsert(records, on_conflict="date")
        .execute()
    )

    print(f"Upserted {len(response.data)} rows into weather_raw")

    return response

# Transform Task
@task
def transform(raw_records: list) -> list:
    # Incremental check
    already_done = {r["date"] for r in supabase.table("weather_enriched").select("date").execute().data}
    raw_rows = [r for r in raw_records if r["date"] not in already_done]
    print(f"Records to process: {len(raw_rows)} ({len(already_done)} already enriched)")

    if not raw_rows:
        print("Nothing to do -- all records already enriched.")
        return []

    # ML classify
    classifier = WeatherClassifier("weather_model/models/weather_classifier.pkl")

    predictions = classifier.predict(raw_rows)
    
    enrichment_records = [
        {
            "date":             row["date"],
            "good_for_running": pred.label == "good",
            "confidence":       round(pred.probability, 4),
            "llm_summary":      None,
        }
        for row, pred in zip(raw_rows, predictions)
    ]

    # How many days were classified as good, and what is the confidence range?
    good_days = [r for r in enrichment_records if r["good_for_running"]]
    confidences = [r['confidence'] for r in enrichment_records]
    skip_days = [r for r in enrichment_records if not r["good_for_running"]]
    
    print(f"Good days: {len(good_days)} ({len(good_days)/len(enrichment_records):.0%})")
    print(f"Skip days: {len(skip_days)}")
    print(f"Confidence range: {min(confidences):.2f} - {max(confidences):.2f}")

    by_date = {r["date"]: r for r in raw_rows}

    # LLM enrich
    for i, record in enumerate(enrichment_records):
        raw = by_date[record["date"]]
        prediction_text = "good for running" if record["good_for_running"] else "not ideal for running"
        user_message = (
            f"Date: {raw['date']}\n"
            f"High: {raw['temperature_2m_max']}°C, Low: {raw['temperature_2m_min']}°C\n"
            f"Precipitation: {raw['precipitation_sum']} mm\n"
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
            print(f"    Processed {i + 1} / {len(enrichment_records)}")

    print(f"Enrichment complete: {len(enrichment_records)}")

    return enrichment_records

# Load_Enriched Task
@task(retries=2, retry_delay_seconds=5)
def load_enriched(enrichment_records: list) -> None:
    if not enrichment_records:
        print("No new enrichment records to load.")
        return
    
    response = (
        supabase.table("weather_enriched")
        .upsert(enrichment_records, on_conflict="date")
        .execute()
    )

    print(f"Upserted {len(response.data)} rows into weather_enriched.")

# Flow
@flow(log_prints=True)
def etl_pipeline():
    # Extract
    raw_records = extract()
    
    # Load Raw
    load_raw(raw_records)

    # Transform
    enrichment = transform(raw_records)

    # Load Enriched
    load_enriched(enrichment)

    print("ETL pipeline for weather data in Greensboro, NC complete.")

if __name__ == "__main__":
    etl_pipeline()