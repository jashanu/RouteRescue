
from pathlib import Path
import pandas as pd


def audit_hourly_demand():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "hourly_demand.parquet"
    )

    print("\n========== LOADING HOURLY DATA ==========")

    df = pd.read_parquet(input_file)

    print(f"Total rows: {len(df):,}")

    print("\n========== DUPLICATE CHECK ==========")

    duplicates = df.duplicated(
        subset=["datetime", "borough"]
    ).sum()

    print(f"Duplicate borough-hour rows: {duplicates:,}")

    print("\n========== ZERO-DEMAND ANALYSIS ==========")

    zero_demand = df[df["incident_count"] == 0]

    print(f"Total zero-demand rows: {len(zero_demand):,}")

    print("\nZero-demand rows by borough:")

    print(
        zero_demand["borough"]
        .value_counts()
        .to_string()
    )

    print("\n========== CITYWIDE HOURLY DEMAND ==========")

    citywide = (
        df.groupby("datetime")["incident_count"]
        .sum()
        .reset_index(name="total_incidents")
    )

    zero_hours = citywide[
        citywide["total_incidents"] == 0
    ]

    print(f"Citywide zero-demand hours: {len(zero_hours)}")

    print(zero_hours.to_string(index=False))

    print("\n========== DAYLIGHT SAVING TIME CHECK ==========")

    dst_dates = [
        "2016-03-13",
        "2016-11-06",
        "2017-03-12",
        "2017-11-05",
        "2018-03-11",
        "2018-11-04"
    ]

    for date in dst_dates:
        start = pd.Timestamp(date)
        end = start + pd.Timedelta(hours=5)

        subset = citywide[
            (citywide["datetime"] >= start)
            & (citywide["datetime"] < end)
        ]

        print(f"\nDST transition date: {date}")
        print(subset.to_string(index=False))

    print("\n========== HOURLY COVERAGE CHECK ==========")

    boroughs_per_hour = (
        df.groupby("datetime")["borough"]
        .nunique()
    )

    incomplete_hours = boroughs_per_hour[
        boroughs_per_hour != 5
    ]

    print(
        f"Hours without exactly five boroughs: "
        f"{len(incomplete_hours)}"
    )

    print("\n========== AUDIT COMPLETE ==========")


if __name__ == "__main__":
    audit_hourly_demand()
