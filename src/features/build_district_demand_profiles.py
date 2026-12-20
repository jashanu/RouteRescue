
from pathlib import Path
import pandas as pd
import numpy as np


DEVELOPMENT_END = "2018-07-01"


def build_district_demand_profiles():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    incident_file = (
        processed_dir / "fdny_ems_2016_2018.parquet"
    )

    metadata_file = (
        processed_dir / "district_metadata.csv"
    )

    print("\n========== LOADING HISTORICAL DATA ==========")

    incidents = pd.read_parquet(
        incident_file,
        columns=[
            "incident_datetime",
            "borough",
            "communitydistrict"
        ]
    )

    metadata = pd.read_csv(metadata_file)

    print(f"Total historical incidents: {len(incidents):,}")
    print(f"Geographic regions: {len(metadata)}")

    print("\n========== STANDARDIZING DATA ==========")

    incidents["incident_datetime"] = pd.to_datetime(
        incidents["incident_datetime"],
        errors="coerce"
    )

    incidents["district_id"] = pd.to_numeric(
        incidents["communitydistrict"],
        errors="coerce"
    ).astype("Int64")

    assert incidents["incident_datetime"].notna().all()

    print("\n========== SELECTING DEVELOPMENT PERIOD ==========")

    development = incidents.loc[
        incidents["incident_datetime"]
        < pd.Timestamp(DEVELOPMENT_END)
    ].copy()

    print(f"Development incidents: {len(development):,}")

    print(
        f"Start date: "
        f"{development['incident_datetime'].min()}"
    )

    print(
        f"End date: "
        f"{development['incident_datetime'].max()}"
    )

    del incidents

    print("\n========== VALIDATING DISTRICT IDENTIFIERS ==========")

    valid_ids = set(metadata["district_id"])

    valid = development["district_id"].isin(valid_ids)

    print(f"Valid district records: {valid.sum():,}")
    print(f"Missing or invalid districts: {(~valid).sum():,}")

    development = development.loc[valid].copy()

    development = development.merge(
        metadata,
        on="district_id",
        how="left",
        validate="many_to_one"
    )

    consistent = (
        development["borough"]
        == development["district_borough"]
    ).fillna(False)

    print(
        f"Conflicting borough records: "
        f"{(~consistent).sum():,}"
    )

    development = development.loc[consistent].copy()

    print(
        f"Records retained for profiles: "
        f"{len(development):,}"
    )

    print("\n========== EXTRACTING TEMPORAL FEATURES ==========")

    development["hour"] = (
        development["incident_datetime"].dt.hour
    )

    development["day_of_week"] = (
        development["incident_datetime"].dt.day_of_week
    )

    print("\n========== CALCULATING DISTRICT DEMAND ==========")

    district_counts = (
        development.groupby(
            [
                "district_id",
                "day_of_week",
                "hour"
            ]
        )
        .size()
        .reset_index(name="incident_count")
    )

    print("\n========== BUILDING COMPLETE PROFILE GRID ==========")

    profile_grid = pd.MultiIndex.from_product(
        [
            sorted(metadata["district_id"].unique()),
            range(7),
            range(24)
        ],
        names=[
            "district_id",
            "day_of_week",
            "hour"
        ]
    ).to_frame(index=False)

    profiles = profile_grid.merge(
        district_counts,
        on=[
            "district_id",
            "day_of_week",
            "hour"
        ],
        how="left",
        validate="one_to_one"
    )

    profiles["incident_count"] = (
        profiles["incident_count"]
        .fillna(0)
        .astype(int)
    )

    profiles = profiles.merge(
        metadata,
        on="district_id",
        how="left",
        validate="many_to_one"
    )

    assert (
        profiles["incident_count"].sum()
        == len(development)
    )

    print(f"Total profile rows: {len(profiles):,}")

    print("\n========== CALCULATING BOROUGH TOTALS ==========")

    profiles["borough_incident_count"] = (
        profiles.groupby(
            [
                "district_borough",
                "day_of_week",
                "hour"
            ]
        )["incident_count"]
        .transform("sum")
    )

    assert (
        profiles["borough_incident_count"] > 0
    ).all()

    print("\n========== CALCULATING DEMAND PROPORTIONS ==========")

    profiles["demand_proportion"] = (
        profiles["incident_count"]
        / profiles["borough_incident_count"]
    )

    profiles["demand_percentage"] = (
        profiles["demand_proportion"] * 100
    )

    print("\n========== VALIDATING DEMAND PROFILES ==========")

    proportion_sums = (
        profiles.groupby(
            [
                "district_borough",
                "day_of_week",
                "hour"
            ]
        )["demand_proportion"]
        .sum()
    )

    valid_proportions = np.allclose(
        proportion_sums.to_numpy(),
        1.0
    )

    print(f"All proportions sum to 1: {valid_proportions}")

    print(f"Minimum group sum: {proportion_sums.min():.8f}")
    print(f"Maximum group sum: {proportion_sums.max():.8f}")

    print(
        f"Negative proportions: "
        f"{(profiles['demand_proportion'] < 0).sum()}"
    )

    print(
        f"Missing proportions: "
        f"{profiles['demand_proportion'].isna().sum()}"
    )

    assert valid_proportions

    assert profiles["demand_proportion"].between(0, 1).all()

    assert len(profiles) == len(metadata) * 7 * 24

    print("\n========== PROFILE SUMMARY ==========")

    print(
        profiles.groupby("district_borough")
        .agg(
            geographic_regions=("district_id", "nunique"),
            profile_rows=("district_id", "size"),
            historical_incidents=("incident_count", "sum")
        )
        .to_string()
    )

    print("\n========== SAMPLE MANHATTAN PROFILE ==========")

    sample = profiles.loc[
        (profiles["district_borough"] == "MANHATTAN")
        & (profiles["day_of_week"] == 0)
        & (profiles["hour"] == 14)
    ]

    print("\nMonday at 2 PM:")

    print(
        sample[
            [
                "district_id",
                "region_type",
                "incident_count",
                "demand_percentage"
            ]
        ]
        .sort_values(
            "demand_percentage",
            ascending=False
        )
        .round(4)
        .to_string(index=False)
    )

    print("\n========== SAMPLE FORECAST DISTRIBUTION ==========")

    example_forecast = 50.0

    sample = sample.copy()

    sample["estimated_demand"] = (
        example_forecast
        * sample["demand_proportion"]
    )

    print(f"Example Manhattan forecast: {example_forecast}")

    print(
        sample[
            [
                "district_id",
                "demand_percentage",
                "estimated_demand"
            ]
        ]
        .round(4)
        .to_string(index=False)
    )

    print(
        f"Total distributed demand: "
        f"{sample['estimated_demand'].sum():.6f}"
    )

    assert np.isclose(
        sample["estimated_demand"].sum(),
        example_forecast
    )

    print("\n========== SAVING OUTPUTS ==========")

    profiles = profiles.sort_values(
        [
            "district_id",
            "day_of_week",
            "hour"
        ]
    ).reset_index(drop=True)

    parquet_file = (
        processed_dir / "district_demand_profiles.parquet"
    )

    profiles.to_parquet(
        parquet_file,
        index=False
    )

    csv_file = (
        processed_dir / "district_demand_profiles.csv"
    )

    profiles.to_csv(
        csv_file,
        index=False
    )

    print(f"Parquet profiles: {parquet_file}")
    print(f"CSV profiles: {csv_file}")

    print("\n========== DEMAND PROFILE GENERATION COMPLETE ==========")


if __name__ == "__main__":
    build_district_demand_profiles()
