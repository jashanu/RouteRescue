
from pathlib import Path
import pandas as pd
import numpy as np


def build_forecasting_features():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "hourly_demand.parquet"
    )

    output_file = (
        project_root
        / "data"
        / "processed"
        / "forecasting_features.parquet"
    )

    print("\n========== LOADING HOURLY DEMAND ==========")

    df = pd.read_parquet(input_file)

    df = df.sort_values(
        ["borough", "datetime"]
    ).reset_index(drop=True)

    original_rows = len(df)

    print(f"Original rows: {original_rows:,}")

    # Create lag features separately for each borough
    print("\n========== CREATING LAG FEATURES ==========")

    lag_hours = [1, 3, 6, 12, 24, 48, 168]

    for lag in lag_hours:
        column_name = f"lag_{lag}"

        df[column_name] = (
            df.groupby("borough")["incident_count"]
            .shift(lag)
        )

        print(f"Created: {column_name}")

    # Create rolling averages using only previous hours
    print("\n========== CREATING ROLLING FEATURES ==========")

    rolling_windows = [3, 6, 12, 24, 168]

    for window in rolling_windows:
        column_name = f"rolling_mean_{window}"

        df[column_name] = (
            df.groupby("borough")["incident_count"]
            .transform(
                lambda x: x.shift(1).rolling(window).mean()
            )
        )

        print(f"Created: {column_name}")

    df["rolling_std_24"] = (
        df.groupby("borough")["incident_count"]
        .transform(
            lambda x: x.shift(1).rolling(24).std()
        )
    )

    print("Created: rolling_std_24")

    # Encode cyclical time features
    print("\n========== CREATING CYCLICAL FEATURES ==========")

    df["hour_sin"] = np.sin(
        2 * np.pi * df["hour"] / 24
    )

    df["hour_cos"] = np.cos(
        2 * np.pi * df["hour"] / 24
    )

    df["weekday_sin"] = np.sin(
        2 * np.pi * df["day_of_week"] / 7
    )

    df["weekday_cos"] = np.cos(
        2 * np.pi * df["day_of_week"] / 7
    )

    df["month_sin"] = np.sin(
        2 * np.pi * (df["month"] - 1) / 12
    )

    df["month_cos"] = np.cos(
        2 * np.pi * (df["month"] - 1) / 12
    )

    # Remove rows without sufficient historical data
    print("\n========== REMOVING INCOMPLETE ROWS ==========")

    df = df.dropna().reset_index(drop=True)

    df = df.sort_values(
        ["datetime", "borough"]
    ).reset_index(drop=True)

    print("\n========== DATASET SUMMARY ==========")

    print(f"Original rows: {original_rows:,}")
    print(f"Final rows: {len(df):,}")
    print(f"Removed rows: {original_rows - len(df):,}")
    print(f"Total columns: {len(df.columns)}")

    print(f"Earliest datetime: {df['datetime'].min()}")
    print(f"Latest datetime: {df['datetime'].max()}")

    print("\n========== DATASET COLUMNS ==========")

    for column in df.columns:
        print(column)

    print("\n========== SAMPLE FEATURES ==========")

    sample_columns = [
        "datetime",
        "borough",
        "incident_count",
        "lag_1",
        "lag_24",
        "lag_168",
        "rolling_mean_24"
    ]

    print(
        df[sample_columns]
        .head(10)
        .to_string(index=False)
    )

    print("\n========== MISSING VALUES ==========")

    print(f"Total missing values: {df.isna().sum().sum():,}")

    df.to_parquet(output_file, index=False)

    print("\n========== DATASET SAVED ==========")
    print(output_file)


if __name__ == "__main__":
    build_forecasting_features()
