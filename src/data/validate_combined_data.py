
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq


def validate_combined_data():
    project_root = Path(__file__).resolve().parents[2]

    file_path = (
        project_root
        / "data"
        / "processed"
        / "fdny_ems_2016_2018.parquet"
    )

    parquet_file = pq.ParquetFile(file_path)

    print("\n========== DATASET VALIDATION ==========")

    print(f"Total records: {parquet_file.metadata.num_rows:,}")
    print(f"Total columns: {len(parquet_file.schema_arrow.names)}")

    print("\n========== DATE RANGE ==========")

    earliest_date = None
    latest_date = None
    missing_dates = 0

    for batch in parquet_file.iter_batches(
        columns=["incident_datetime"],
        batch_size=50000
    ):
        values = batch.column(0).to_pylist()

        dates = pd.to_datetime(
            values,
            format="%Y-%m-%dT%H:%M:%S.%f",
            errors="coerce"
        )

        missing_dates += dates.isna().sum()

        batch_min = dates.min()
        batch_max = dates.max()

        if pd.notna(batch_min):
            if earliest_date is None or batch_min < earliest_date:
                earliest_date = batch_min

        if pd.notna(batch_max):
            if latest_date is None or batch_max > latest_date:
                latest_date = batch_max

    print(f"Earliest incident: {earliest_date}")
    print(f"Latest incident: {latest_date}")
    print(f"Missing incident dates: {missing_dates:,}")

    print("\n========== INCIDENT ID VALIDATION ==========")

    unique_ids = set()
    missing_ids = 0
    duplicate_ids = 0

    for batch in parquet_file.iter_batches(
        columns=["incident_id"],
        batch_size=50000
    ):
        for incident_id in batch.column(0).to_pylist():
            if incident_id is None or incident_id.strip() == "":
                missing_ids += 1
            elif incident_id in unique_ids:
                duplicate_ids += 1
            else:
                unique_ids.add(incident_id)

    print(f"Unique incident IDs: {len(unique_ids):,}")
    print(f"Missing incident IDs: {missing_ids:,}")
    print(f"Duplicate incident IDs: {duplicate_ids:,}")

    print("\n========== VALIDATION COMPLETE ==========")


if __name__ == "__main__":
    validate_combined_data()
