
from pathlib import Path
import pandas as pd
import geopandas as gpd


def audit_community_districts():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    incident_file = (
        processed_dir / "fdny_ems_2016_2018.parquet"
    )

    boundary_file = (
        project_root
        / "data"
        / "external"
        / "geospatial"
        / "community_district_boundaries.geojson"
    )

    print("\n========== LOADING DATA ==========")

    incidents = pd.read_parquet(
        incident_file,
        columns=[
            "incident_id",
            "borough",
            "communitydistrict"
        ]
    )

    boundaries = gpd.read_file(boundary_file)

    print(f"Total incidents: {len(incidents):,}")
    print(f"Geographic regions: {len(boundaries)}")

    print("\n========== STANDARDIZING DISTRICT IDS ==========")

    incidents["district_id"] = pd.to_numeric(
        incidents["communitydistrict"],
        errors="coerce"
    ).astype("Int64")

    boundaries["district_id"] = pd.to_numeric(
        boundaries["boro_cd"],
        errors="coerce"
    ).astype("Int64")

    borough_mapping = {
        1: "MANHATTAN",
        2: "BRONX",
        3: "BROOKLYN",
        4: "QUEENS",
        5: "RICHMOND / STATEN ISLAND"
    }

    incidents["district_borough"] = (
        incidents["district_id"] // 100
    ).map(borough_mapping)

    boundaries["district_borough"] = (
        boundaries["district_id"] // 100
    ).map(borough_mapping)

    print("\n========== EXPECTED REGIONS BY BOROUGH ==========")

    print(
        boundaries.groupby("district_borough")
        .size()
        .to_string()
    )

    print("\n========== CHECKING BOROUGH CONSISTENCY ==========")

    valid_ids = set(boundaries["district_id"].dropna())

    valid = incidents["district_id"].isin(valid_ids)

    valid_incidents = incidents.loc[valid].copy()

    consistent = (
        valid_incidents["borough"]
        == valid_incidents["district_borough"]
    ).fillna(False)

    mismatches = valid_incidents.loc[~consistent].copy()

    print(f"Valid district records: {len(valid_incidents):,}")

    print(f"Consistent records: {consistent.sum():,}")

    print(f"Inconsistent records: {len(mismatches):,}")

    print(
        f"Consistency rate: "
        f"{consistent.mean() * 100:.4f}%"
    )

    print("\n========== BOROUGH CROSS-TABULATION ==========")

    cross_tab = pd.crosstab(
        valid_incidents["borough"],
        valid_incidents["district_borough"]
    )

    print(cross_tab.to_string())

    print("\n========== MISMATCH PATTERNS ==========")

    mismatch_summary = (
        mismatches.groupby(
            ["borough", "district_borough"],
            dropna=False
        )
        .size()
        .reset_index(name="incident_count")
        .sort_values(
            "incident_count",
            ascending=False
        )
    )

    print(mismatch_summary.to_string(index=False))

    print("\n========== CLASSIFYING GEOGRAPHIC REGIONS ==========")

    district_limits = {
        1: 12,
        2: 12,
        3: 18,
        4: 14,
        5: 3
    }

    boundaries["borough_code"] = (
        boundaries["district_id"] // 100
    )

    boundaries["district_number"] = (
        boundaries["district_id"] % 100
    )

    boundaries["district_limit"] = (
        boundaries["borough_code"]
        .map(district_limits)
    )

    regular_district = (
        (boundaries["district_number"] >= 1)
        & (
            boundaries["district_number"]
            <= boundaries["district_limit"]
        )
    )

    boundaries["region_type"] = "Joint Interest Area"

    boundaries.loc[
        regular_district,
        "region_type"
    ] = "Community District"

    print("\nGeographic region counts:")

    print(
        boundaries["region_type"]
        .value_counts()
        .to_string()
    )

    region_mapping = (
        boundaries.set_index("district_id")
        ["region_type"]
        .to_dict()
    )

    valid_incidents["region_type"] = (
        valid_incidents["district_id"]
        .map(region_mapping)
    )

    print("\n========== DEMAND BY REGION TYPE ==========")

    region_summary = (
        valid_incidents.groupby("region_type")
        .size()
        .reset_index(name="total_incidents")
    )

    region_summary["percentage"] = (
        region_summary["total_incidents"]
        / len(valid_incidents)
        * 100
    )

    print(
        region_summary.round(4)
        .to_string(index=False)
    )

    print("\n========== JOINT INTEREST AREA DEMAND ==========")

    joint_areas = (
        valid_incidents.loc[
            valid_incidents["region_type"]
            == "Joint Interest Area"
        ]
        .groupby("district_id")
        .size()
        .reset_index(name="total_incidents")
        .sort_values(
            "total_incidents",
            ascending=False
        )
    )

    print(joint_areas.to_string(index=False))

    print("\n========== SAVING AUDIT RESULTS ==========")

    cross_tab.to_csv(
        processed_dir / "district_borough_cross_tab.csv"
    )

    mismatch_summary.to_csv(
        processed_dir / "district_borough_mismatches.csv",
        index=False
    )

    region_summary.to_csv(
        processed_dir / "district_region_summary.csv",
        index=False
    )

    boundaries[
        [
            "district_id",
            "district_borough",
            "region_type"
        ]
    ].to_csv(
        processed_dir / "district_metadata.csv",
        index=False
    )

    print("\n========== AUDIT COMPLETE ==========")


if __name__ == "__main__":
    audit_community_districts()
