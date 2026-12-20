
from pathlib import Path

import pandas as pd


def analyze_ems_data():
    project_root = Path(__file__).resolve().parents[2]
    file_path = project_root / "data" / "raw" / "fdny_ems_sample.csv"

    df = pd.read_csv(file_path)

    # Convert incident datetime into a proper datetime type
    df["incident_datetime"] = pd.to_datetime(
        df["incident_datetime"],
        errors="coerce"
    )

    print("\n========== DATE RANGE ==========")
    print(f"Earliest incident: {df['incident_datetime'].min()}")
    print(f"Latest incident:   {df['incident_datetime'].max()}")

    print("\n========== INCIDENTS BY BOROUGH ==========")
    print(df["borough"].value_counts(dropna=False))

    print("\n========== TOP 15 INITIAL CALL TYPES ==========")
    print(df["initial_call_type"].value_counts().head(15))

    print("\n========== DISPATCH VALIDITY INDICATOR ==========")
    print(df["valid_dispatch_rspns_time_indc"].value_counts(dropna=False))

    print("\n========== INCIDENT RESPONSE VALIDITY ==========")
    print(df["valid_incident_rspns_time_indc"].value_counts(dropna=False))

    print("\n========== RESPONSE TIME ANALYSIS ==========")

    time_columns = [
        "dispatch_response_seconds_qy",
        "incident_response_seconds_qy",
        "incident_travel_tm_seconds_qy"
    ]

    for column in time_columns:
        print(f"\n--- {column} ---")

        print(df[column].describe(
            percentiles=[0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
        ))

        print(f"Zero values: {(df[column] == 0).sum()}")
        print(f"Missing values: {df[column].isna().sum()}")

    print("\n========== INCIDENTS BY DISPATCH AREA ==========")
    print(df["incident_dispatch_area"].value_counts().head(15))


if __name__ == "__main__":
    analyze_ems_data()
