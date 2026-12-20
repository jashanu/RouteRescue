
from pathlib import Path
import pandas as pd
import geopandas as gpd


def analyze_community_districts():

    project_root = Path(__file__).resolve().parents[2]

    incident_file = (
        project_root
        / "data"
        / "processed"
        / "fdny_ems_2016_2018.parquet"
    )

    boundary_file = (
        project_root
        / "data"
        / "external"
        / "geospatial"
        / "community_district_boundaries.geojson"
    )

    print("\n========== LOADING INCIDENT DATA ==========")

    incidents = pd.read_parquet(
        incident_file,
        columns=[
            "incident_id",
            "borough",
            "communitydistrict"
        ]
    )

    print(f"Total incidents: {len(incidents):,}")

    print("\n========== LOADING DISTRICT BOUNDARIES ==========")

    boundaries = gpd.read_file(boundary_file)

    print(f"Geographic regions: {len(boundaries)}")

    print("\n========== STANDARDIZING DISTRICT IDENTIFIERS ==========")

    incidents["district_id"] = pd.to_numeric(
        incidents["communitydistrict"],
        errors="coerce"
    ).astype("Int64")

    boundaries["district_id"] = pd.to_numeric(
        boundaries["boro_cd"],
        errors="coerce"
    ).astype("Int64")

    print("\nBoundary district identifiers:")

    print(
        sorted(
            boundaries["district_id"]
            .dropna()
            .unique()
            .tolist()
        )
    )

    print("\nIncident district identifiers:")

    print(
        sorted(
            incidents["district_id"]
            .dropna()
            .unique()
            .tolist()
        )
    )

    print("\n========== MISSING DISTRICT IDENTIFIERS ==========")

    missing = incidents["district_id"].isna().sum()

    print(f"Missing district identifiers: {missing:,}")

    print(
        f"Missing percentage: "
        f"{missing / len(incidents) * 100:.2f}%"
    )

    print("\n========== CHECKING GEOGRAPHIC MATCHES ==========")

    boundary_ids = set(
        boundaries["district_id"].dropna()
    )

    matched = incidents["district_id"].isin(boundary_ids)

    unmatched = (
        incidents["district_id"].notna()
        & ~matched
    )

    print(f"Matched incidents: {matched.sum():,}")
    print(f"Unmatched incidents: {unmatched.sum():,}")
    print(f"Missing district IDs: {missing:,}")

    print(
        f"Geographic match rate: "
        f"{matched.mean() * 100:.2f}%"
    )

    print("\n========== UNMATCHED DISTRICT IDENTIFIERS ==========")

    print(
        incidents.loc[unmatched, "district_id"]
        .value_counts()
        .to_string()
    )

    print("\n========== INCIDENTS BY DISTRICT ==========")

    district_summary = (
        incidents.loc[matched]
        .groupby("district_id")
        .size()
        .reset_index(name="total_incidents")
        .sort_values(
            "total_incidents",
            ascending=False
        )
    )

    print(f"Matched geographic regions: {len(district_summary)}")

    print("\nTop 15 highest-demand regions:")

    print(
        district_summary.head(15)
        .to_string(index=False)
    )

    print("\nTop 10 lowest-demand regions:")

    print(
        district_summary.tail(10)
        .sort_values("total_incidents")
        .to_string(index=False)
    )

    print("\n========== INCIDENTS BY BOROUGH AND DISTRICT ==========")

    borough_district_summary = (
        incidents.loc[matched]
        .groupby("borough")
        .agg(
            total_incidents=("incident_id", "count"),
            unique_districts=("district_id", "nunique")
        )
        .reset_index()
    )

    print(
        borough_district_summary
        .to_string(index=False)
    )

    print("\n========== SAVING RESULTS ==========")

    output_file = (
        project_root
        / "data"
        / "processed"
        / "community_district_demand.csv"
    )

    district_summary.to_csv(
        output_file,
        index=False
    )

    print(f"Saved: {output_file}")

    print("\n========== ANALYSIS COMPLETE ==========")


if __name__ == "__main__":
    analyze_community_districts()
