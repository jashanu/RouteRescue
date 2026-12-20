
from pathlib import Path
import pandas as pd


def build_hourly_demand():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "fdny_ems_2016_2018.parquet"
    )

    output_file = (
        project_root
        / "data"
        / "processed"
        / "hourly_demand.parquet"
    )

    print("\n========== LOADING INCIDENT DATA ==========")

    df = pd.read_parquet(
        input_file,
        columns=["incident_datetime", "borough"]
    )

    df["incident_datetime"] = pd.to_datetime(
        df["incident_datetime"],
        format="%Y-%m-%dT%H:%M:%S.%f",
        errors="coerce"
    )

    df = df.dropna(
        subset=["incident_datetime", "borough"]
    )

    original_count = len(df)

    # Keep the five recognized NYC boroughs
    boroughs = [
        "BRONX",
        "BROOKLYN",
        "MANHATTAN",
        "QUEENS",
        "RICHMOND / STATEN ISLAND"
    ]

    df = df[df["borough"].isin(boroughs)].copy()

    print(f"Original incidents: {original_count:,}")
    print(f"Retained incidents: {len(df):,}")
    print(f"Excluded incidents: {original_count - len(df):,}")

    print("\n========== AGGREGATING HOURLY DEMAND ==========")

    # Round each incident timestamp down to its hour
    df["datetime"] = df["incident_datetime"].dt.floor("h")

    hourly_demand = (
        df.groupby(["datetime", "borough"])
        .size()
        .reset_index(name="incident_count")
    )

    # Create a complete hourly timeline
    all_hours = pd.date_range(
        start="2016-01-01 00:00:00",
        end="2018-12-31 23:00:00",
        freq="h"
    )

    # Include every borough for every hour
    full_index = pd.MultiIndex.from_product(
        [all_hours, boroughs],
        names=["datetime", "borough"]
    )

    hourly_demand = (
        hourly_demand
        .set_index(["datetime", "borough"])
        .reindex(full_index, fill_value=0)
        .reset_index()
    )

    print("\n========== CREATING TIME FEATURES ==========")

    hourly_demand["year"] = hourly_demand["datetime"].dt.year
    hourly_demand["month"] = hourly_demand["datetime"].dt.month
    hourly_demand["day"] = hourly_demand["datetime"].dt.day
    hourly_demand["hour"] = hourly_demand["datetime"].dt.hour

    hourly_demand["day_of_week"] = (
        hourly_demand["datetime"].dt.day_of_week
    )

    hourly_demand["is_weekend"] = (
        hourly_demand["day_of_week"] >= 5
    ).astype(int)

    hourly_demand = hourly_demand.sort_values(
        ["datetime", "borough"]
    ).reset_index(drop=True)

    print("\n========== DATASET SUMMARY ==========")

    print(f"Total rows: {len(hourly_demand):,}")
    print(f"Total hours: {len(all_hours):,}")
    print(f"Total boroughs: {len(boroughs)}")

    print(
        f"Total incidents: "
        f"{hourly_demand['incident_count'].sum():,}"
    )

    print(
        f"Zero-demand rows: "
        f"{(hourly_demand['incident_count'] == 0).sum():,}"
    )

    print("\n========== DEMAND STATISTICS ==========")

    print(hourly_demand["incident_count"].describe())

    print("\n========== SAMPLE DATA ==========")

    print(hourly_demand.head(15).to_string(index=False))

    # Validate that aggregation preserved all retained incidents
    assert hourly_demand["incident_count"].sum() == len(df)

    hourly_demand.to_parquet(output_file, index=False)

    print("\n========== DATASET SAVED ==========")
    print(output_file)


if __name__ == "__main__":
    build_hourly_demand()
