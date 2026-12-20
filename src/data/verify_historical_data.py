
from pathlib import Path

import pandas as pd


def verify_data():
    project_root = Path(__file__).resolve().parents[2]

    file_path = (
        project_root
        / "data"
        / "raw"
        / "historical"
        / "fdny_ems_2016.parquet"
    )

    df = pd.read_parquet(file_path)

    print("\n========== 2016 DATA VERIFICATION ==========")
    print(f"Total records: {len(df):,}")
    print(f"Unique incident IDs: {df['incident_id'].nunique():,}")
    print(f"Duplicate incident IDs: {df['incident_id'].duplicated().sum()}")

    dates = pd.to_datetime(df["incident_datetime"], errors="coerce")

    print(f"Earliest incident: {dates.min()}")
    print(f"Latest incident: {dates.max()}")

    print(f"Missing incident IDs: {df['incident_id'].isna().sum()}")

    print("\n========== DATA SAMPLE ==========")
    print(df.head(3).to_string())


if __name__ == "__main__":
    verify_data()
