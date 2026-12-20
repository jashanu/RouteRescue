
from pathlib import Path

import pandas as pd


def inspect_ems_data():
    project_root = Path(__file__).resolve().parents[2]
    file_path = project_root / "data" / "raw" / "fdny_ems_sample.csv"

    df = pd.read_csv(file_path)

    print("\n========== DATASET OVERVIEW ==========")
    print(f"Rows: {df.shape[0]}")
    print(f"Columns: {df.shape[1]}")

    print("\n========== COLUMN NAMES ==========")
    for column in df.columns:
        print(column)

    print("\n========== FIRST 5 RECORDS ==========")
    print(df.head().to_string())

    print("\n========== DATA TYPES ==========")
    print(df.dtypes)

    print("\n========== MISSING VALUES ==========")
    missing = df.isnull().sum()
    print(missing[missing > 0].sort_values(ascending=False))

    print("\n========== DUPLICATE RECORDS ==========")
    print(f"Duplicates: {df.duplicated().sum()}")

    print("\n========== NUMERICAL SUMMARY ==========")
    print(df.describe().to_string())


if __name__ == "__main__":
    inspect_ems_data()
