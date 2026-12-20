
from pathlib import Path
import pandas as pd


def filter_dst_features():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "forecasting_features.parquet"
    )

    output_file = (
        project_root
        / "data"
        / "processed"
        / "forecasting_features_clean.parquet"
    )

    print("\n========== LOADING FORECASTING DATA ==========")

    df = pd.read_parquet(input_file)

    original_rows = len(df)

    print(f"Original rows: {original_rows:,}")

    print("\n========== IDENTIFYING DST TRANSITIONS ==========")

    dst_hours = pd.to_datetime([
        "2016-03-13 02:00:00",
        "2016-11-06 01:00:00",
        "2017-03-12 02:00:00",
        "2017-11-05 01:00:00",
        "2018-03-11 02:00:00",
        "2018-11-04 01:00:00"
    ])

    max_lookback = 168

    affected_mask = pd.Series(
        False,
        index=df.index
    )

    for transition in dst_hours:

        affected_end = (
            transition
            + pd.Timedelta(hours=max_lookback)
        )

        transition_mask = (
            (df["datetime"] >= transition)
            & (df["datetime"] <= affected_end)
        )

        affected_mask |= transition_mask

        print(f"\nTransition: {transition}")
        print(f"Affected until: {affected_end}")
        print(f"Affected rows: {transition_mask.sum():,}")

    print("\n========== FILTERING DATA ==========")

    clean_df = df.loc[
        ~affected_mask
    ].copy().reset_index(drop=True)

    removed_rows = original_rows - len(clean_df)

    removed_percentage = (
        removed_rows / original_rows
    ) * 100

    print(f"Original rows: {original_rows:,}")
    print(f"Removed rows: {removed_rows:,}")
    print(f"Remaining rows: {len(clean_df):,}")
    print(f"Percentage removed: {removed_percentage:.2f}%")

    print("\n========== CHRONOLOGICAL SPLIT ==========")

    train = clean_df[
        clean_df["datetime"] < "2018-01-01"
    ]

    validation = clean_df[
        (clean_df["datetime"] >= "2018-01-01")
        & (clean_df["datetime"] < "2018-07-01")
    ]

    test = clean_df[
        clean_df["datetime"] >= "2018-07-01"
    ]

    print(f"Training rows: {len(train):,}")
    print(f"Validation rows: {len(validation):,}")
    print(f"Testing rows: {len(test):,}")

    print("\n========== VALIDATION CHECKS ==========")

    duplicates = clean_df.duplicated(
        subset=["datetime", "borough"]
    ).sum()

    missing_values = clean_df.isna().sum().sum()

    print(f"Duplicate rows: {duplicates:,}")
    print(f"Missing values: {missing_values:,}")

    assert duplicates == 0
    assert missing_values == 0

    clean_df.to_parquet(
        output_file,
        index=False
    )

    print("\n========== CLEAN DATASET SAVED ==========")

    print(output_file)


if __name__ == "__main__":
    filter_dst_features()
