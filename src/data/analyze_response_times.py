
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq


def analyze_response_times():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "fdny_ems_2016_2018.parquet"
    )

    parquet_file = pq.ParquetFile(input_file)

    columns = [
        "dispatch_response_seconds_qy",
        "valid_dispatch_rspns_time_indc",
        "incident_response_seconds_qy",
        "valid_incident_rspns_time_indc",
        "incident_travel_tm_seconds_qy",
    ]

    frames = []

    print("\n========== LOADING RESPONSE-TIME DATA ==========")

    for batch in parquet_file.iter_batches(
        columns=columns,
        batch_size=50000
    ):
        frames.append(batch.to_pandas())

    df = pd.concat(frames, ignore_index=True)

    numeric_columns = [
        "dispatch_response_seconds_qy",
        "incident_response_seconds_qy",
        "incident_travel_tm_seconds_qy",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    print(f"Records analyzed: {len(df):,}")

    print("\n========== VALIDITY INDICATORS ==========")

    for column in [
        "valid_dispatch_rspns_time_indc",
        "valid_incident_rspns_time_indc",
    ]:
        print(f"\n{column}:")
        print(df[column].value_counts(dropna=False).to_string())

    print("\n========== RESPONSE-TIME SUMMARY ==========")

    for column in numeric_columns:
        print(f"\n{column}")

        print(f"Missing: {df[column].isna().sum():,}")
        print(f"Zero values: {(df[column] == 0).sum():,}")
        print(f"Negative values: {(df[column] < 0).sum():,}")

        print("\nDescriptive statistics:")

        print(
            df[column]
            .describe(
                percentiles=[
                    0.25,
                    0.50,
                    0.75,
                    0.90,
                    0.95,
                    0.99,
                ]
            )
            .to_string()
        )

    print("\n========== ANALYSIS COMPLETE ==========")


if __name__ == "__main__":
    analyze_response_times()
