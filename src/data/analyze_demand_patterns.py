
from pathlib import Path
import pandas as pd


def analyze_demand_patterns():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "fdny_ems_2016_2018.parquet"
    )

    output_dir = project_root / "data" / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING INCIDENT DATA ==========")

    df = pd.read_parquet(
        input_file,
        columns=["incident_id", "incident_datetime", "borough"]
    )

    df["incident_datetime"] = pd.to_datetime(
        df["incident_datetime"],
        format="%Y-%m-%dT%H:%M:%S.%f",
        errors="coerce"
    )

    df = df.dropna(subset=["incident_datetime", "borough"])

    # Extract time-related features
    df["year"] = df["incident_datetime"].dt.year
    df["month"] = df["incident_datetime"].dt.month
    df["hour"] = df["incident_datetime"].dt.hour
    df["weekday"] = df["incident_datetime"].dt.dayofweek

    weekday_names = {
        0: "Monday",
        1: "Tuesday",
        2: "Wednesday",
        3: "Thursday",
        4: "Friday",
        5: "Saturday",
        6: "Sunday"
    }

    df["weekday_name"] = df["weekday"].map(weekday_names)

    print(f"Records analyzed: {len(df):,}")

    # 1. Incidents by borough
    print("\n========== INCIDENTS BY BOROUGH ==========")

    borough_counts = (
        df.groupby("borough")
        .size()
        .sort_values(ascending=False)
        .reset_index(name="incident_count")
    )

    print(borough_counts.to_string(index=False))

    borough_counts.to_csv(
        output_dir / "incidents_by_borough.csv",
        index=False
    )

    # 2. Incidents by year
    print("\n========== INCIDENTS BY YEAR ==========")

    yearly_counts = (
        df.groupby("year")
        .size()
        .reset_index(name="incident_count")
    )

    print(yearly_counts.to_string(index=False))

    yearly_counts.to_csv(
        output_dir / "incidents_by_year.csv",
        index=False
    )

    # 3. Incidents by hour
    print("\n========== INCIDENTS BY HOUR ==========")

    hourly_counts = (
        df.groupby("hour")
        .size()
        .reset_index(name="incident_count")
        .sort_values("hour")
    )

    print(hourly_counts.to_string(index=False))

    hourly_counts.to_csv(
        output_dir / "incidents_by_hour.csv",
        index=False
    )

    # 4. Incidents by weekday
    print("\n========== INCIDENTS BY DAY OF WEEK ==========")

    weekday_counts = (
        df.groupby(["weekday", "weekday_name"])
        .size()
        .reset_index(name="incident_count")
        .sort_values("weekday")
    )

    print(weekday_counts.to_string(index=False))

    weekday_counts.to_csv(
        output_dir / "incidents_by_weekday.csv",
        index=False
    )

    # 5. Incidents by month
    print("\n========== INCIDENTS BY MONTH ==========")

    monthly_counts = (
        df.groupby("month")
        .size()
        .reset_index(name="incident_count")
        .sort_values("month")
    )

    print(monthly_counts.to_string(index=False))

    monthly_counts.to_csv(
        output_dir / "incidents_by_month.csv",
        index=False
    )

    # 6. Borough demand by hour
    print("\n========== BOROUGH DEMAND BY HOUR ==========")

    borough_hour = pd.crosstab(
        df["borough"],
        df["hour"]
    )

    print(borough_hour.to_string())

    borough_hour.to_csv(
        output_dir / "borough_demand_by_hour.csv"
    )

    print("\n========== ANALYSIS COMPLETE ==========")
    print(f"Reports saved to: {output_dir}")


if __name__ == "__main__":
    analyze_demand_patterns()
