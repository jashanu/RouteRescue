from pathlib import Path

import pandas as pd
from sqlalchemy import text

from database.connection import engine

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data" / "processed"

datasets = [
    {
        "table": "hourly_demand",
        "file": "hourly_demand.parquet",
        "expected_rows": 131520,
        "columns": [
            "datetime",
            "borough",
            "incident_count"
        ]
    },
    {
        "table": "district_forecasts",
        "file": "district_test_predictions.parquet",
        "expected_rows": 301537,
        "columns": [
            "datetime",
            "district_id",
            "predicted_district_demand",
            "actual_district_demand",
            "historical_average"
        ]
    },
    {
        "table": "travel_times",
        "file": "district_travel_times.parquet",
        "expected_rows": 5041,
        "columns": [
            "origin_district",
            "destination_district",
            "geodesic_distance_km",
            "estimated_road_distance_km",
            "estimated_travel_minutes"
        ]
    }
]

print("\n========== PROCESSED DATA IMPORT ==========")

with engine.begin() as connection:

    for dataset in datasets:
        table = dataset["table"]
        file_path = DATA_DIR / dataset["file"]

        print(f"\nImporting {table}...")

        df = pd.read_parquet(
            file_path,
            columns=dataset["columns"]
        )

        assert len(df) == dataset["expected_rows"]
        assert not df.isna().any().any()

        if "datetime" in df.columns:
            df["datetime"] = pd.to_datetime(df["datetime"])

        # Clear previous imported data
        connection.execute(
            text(f"DELETE FROM {table}")
        )

        # Insert records in batches
        df.to_sql(
            name=table,
            con=connection,
            if_exists="append",
            index=False,
            chunksize=5000
        )

        # Validate imported row count
        count = connection.execute(
            text(f"SELECT COUNT(*) FROM {table}")
        ).scalar()

        assert count == dataset["expected_rows"]

        print(f"Rows imported: {count:,}")
        print("Validation passed.")

print("\n========== IMPORT COMPLETE ==========")
print("All datasets imported successfully.")