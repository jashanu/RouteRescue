
from pathlib import Path
import pandas as pd
import numpy as np
import json


# Configurable simulation assumptions

ROAD_DISTANCE_FACTOR = 1.4

AVERAGE_SPEED_KMH = 30

LOCAL_OVERHEAD_MINUTES = 3

COVERAGE_THRESHOLDS = [5, 8, 10, 15, 20]


def build_travel_time_matrix():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    print("\n========== LOADING DISTANCE DATA ==========")

    distance_matrix = np.load(
        processed_dir / "district_distance_matrix.npy"
    )

    district_ids = np.load(
        processed_dir / "district_distance_ids.npy"
    )

    locations = pd.read_csv(
        processed_dir / "district_locations.csv"
    )

    locations = (
        locations.set_index("district_id")
        .loc[district_ids]
        .reset_index()
    )

    number_of_locations = len(district_ids)

    print(f"Geographic locations: {number_of_locations}")

    print(f"Distance matrix shape: {distance_matrix.shape}")

    assert distance_matrix.shape == (
        number_of_locations,
        number_of_locations
    )

    assert np.isfinite(distance_matrix).all()

    assert (distance_matrix >= 0).all()

    assert len(np.unique(district_ids)) == number_of_locations

    print("\n========== SIMULATION ASSUMPTIONS ==========")

    print(
        f"Road distance factor: "
        f"{ROAD_DISTANCE_FACTOR}"
    )

    print(
        f"Average travel speed: "
        f"{AVERAGE_SPEED_KMH} km/h"
    )

    print(
        f"Local movement and overhead: "
        f"{LOCAL_OVERHEAD_MINUTES} minutes"
    )

    assert ROAD_DISTANCE_FACTOR >= 1

    assert AVERAGE_SPEED_KMH > 0

    assert LOCAL_OVERHEAD_MINUTES > 0

    print("\n========== ESTIMATING ROAD DISTANCES ==========")

    estimated_road_distances = (
        distance_matrix * ROAD_DISTANCE_FACTOR
    )

    print("\n========== CALCULATING TRAVEL TIMES ==========")

    travel_time_matrix = (
        estimated_road_distances
        / AVERAGE_SPEED_KMH
        * 60
        + LOCAL_OVERHEAD_MINUTES
    )

    print("\n========== VALIDATING TRAVEL TIMES ==========")

    symmetric = np.allclose(
        travel_time_matrix,
        travel_time_matrix.T
    )

    valid_diagonal = np.allclose(
        np.diag(travel_time_matrix),
        LOCAL_OVERHEAD_MINUTES
    )

    negative_times = (
        travel_time_matrix < 0
    ).sum()

    missing_times = (
        np.isnan(travel_time_matrix).sum()
    )

    print(f"Symmetric matrix: {symmetric}")

    print(f"Valid diagonal: {valid_diagonal}")

    print(f"Negative travel times: {negative_times}")

    print(f"Missing travel times: {missing_times}")

    assert symmetric

    assert valid_diagonal

    assert negative_times == 0

    assert missing_times == 0

    assert np.isfinite(travel_time_matrix).all()

    print("\n========== TRAVEL TIME STATISTICS ==========")

    off_diagonal = travel_time_matrix[
        ~np.eye(number_of_locations, dtype=bool)
    ]

    print(
        f"Within-district estimate: "
        f"{LOCAL_OVERHEAD_MINUTES:.2f} minutes"
    )

    print(
        f"Minimum interdistrict time: "
        f"{off_diagonal.min():.2f} minutes"
    )

    print(
        f"Maximum interdistrict time: "
        f"{off_diagonal.max():.2f} minutes"
    )

    print(
        f"Average interdistrict time: "
        f"{off_diagonal.mean():.2f} minutes"
    )

    print(
        f"Median interdistrict time: "
        f"{np.median(off_diagonal):.2f} minutes"
    )

    print(
        f"95th percentile interdistrict time: "
        f"{np.percentile(off_diagonal, 95):.2f} minutes"
    )

    print("\n========== CREATING TRAVEL TIME DATAFRAME ==========")

    travel_time_df = pd.DataFrame(
        travel_time_matrix,
        index=district_ids,
        columns=district_ids
    )

    travel_time_df.index.name = "origin_district"

    travel_time_df.columns.name = "destination_district"

    print("\nSample travel time matrix (minutes):")

    print(
        travel_time_df.iloc[:10, :10]
        .round(2)
        .to_string()
    )

    print("\n========== ANALYZING COVERAGE THRESHOLDS ==========")

    coverage_records = []

    for threshold in COVERAGE_THRESHOLDS:

        coverage_matrix = (
            travel_time_matrix <= threshold
        )

        reachable_regions = coverage_matrix.sum(axis=1)

        coverage_records.append({
            "threshold_minutes": threshold,
            "average_reachable_regions": (
                reachable_regions.mean()
            ),
            "minimum_reachable_regions": (
                reachable_regions.min()
            ),
            "maximum_reachable_regions": (
                reachable_regions.max()
            ),
            "reachable_pair_percentage": (
                coverage_matrix.mean() * 100
            )
        })

    coverage_summary = pd.DataFrame(
        coverage_records
    )

    print(
        coverage_summary.round(2)
        .to_string(index=False)
    )

    print("\n========== ANALYZING DISTRICT COVERAGE ==========")

    district_coverage = locations[
        [
            "district_id",
            "district_borough",
            "region_type",
            "average_hourly_demand"
        ]
    ].copy()

    historical_demand = (
        locations["average_hourly_demand"]
        .to_numpy()
    )

    for threshold in COVERAGE_THRESHOLDS:

        reachable = (
            travel_time_matrix <= threshold
        )

        district_coverage[
            f"reachable_regions_{threshold}min"
        ] = reachable.sum(axis=1)

        district_coverage[
            f"reachable_demand_{threshold}min"
        ] = reachable @ historical_demand

    print("\nCoverage within 15 simulated minutes:")

    print(
        district_coverage[
            [
                "district_id",
                "district_borough",
                "reachable_regions_15min",
                "reachable_demand_15min"
            ]
        ]
        .sort_values(
            "reachable_demand_15min",
            ascending=False
        )
        .head(10)
        .round(2)
        .to_string(index=False)
    )

    print("\n========== CREATING LONG-FORM DATA ==========")

    travel_records = []

    for i in range(number_of_locations):

        for j in range(number_of_locations):

            travel_records.append({
                "origin_district": district_ids[i],
                "destination_district": district_ids[j],
                "geodesic_distance_km": (
                    distance_matrix[i, j]
                ),
                "estimated_road_distance_km": (
                    estimated_road_distances[i, j]
                ),
                "estimated_travel_minutes": (
                    travel_time_matrix[i, j]
                )
            })

    travel_long = pd.DataFrame(travel_records)

    print("\n========== SAVING OUTPUTS ==========")

    matrix_file = (
        processed_dir / "district_travel_time_matrix.csv"
    )

    travel_time_df.to_csv(
        matrix_file,
        float_format="%.6f"
    )

    numpy_file = (
        processed_dir / "district_travel_time_matrix.npy"
    )

    np.save(
        numpy_file,
        travel_time_matrix
    )

    long_file = (
        processed_dir / "district_travel_times.parquet"
    )

    travel_long.to_parquet(
        long_file,
        index=False
    )

    coverage_file = (
        processed_dir / "coverage_threshold_summary.csv"
    )

    coverage_summary.to_csv(
        coverage_file,
        index=False
    )

    district_coverage_file = (
        processed_dir / "district_coverage_summary.csv"
    )

    district_coverage.to_csv(
        district_coverage_file,
        index=False
    )

    assumptions_file = (
        processed_dir / "travel_time_assumptions.json"
    )

    assumptions = {
        "model_type": "geodesic_travel_time_simulation",
        "road_distance_factor": ROAD_DISTANCE_FACTOR,
        "average_speed_kmh": AVERAGE_SPEED_KMH,
        "local_overhead_minutes": LOCAL_OVERHEAD_MINUTES,
        "coverage_thresholds_minutes": COVERAGE_THRESHOLDS,
        "validated_against_road_network": False,
        "intended_use": "Research and planning simulation only"
    }

    with open(assumptions_file, "w") as file:

        json.dump(
            assumptions,
            file,
            indent=4
        )

    print(f"Travel time matrix: {matrix_file}")

    print(f"NumPy matrix: {numpy_file}")

    print(f"Long-form travel times: {long_file}")

    print(f"Coverage summary: {coverage_file}")

    print(f"District coverage: {district_coverage_file}")

    print(f"Simulation assumptions: {assumptions_file}")

    print(f"Total travel time records: {len(travel_long):,}")

    print("\n========== TRAVEL TIME MATRIX COMPLETE ==========")


if __name__ == "__main__":
    build_travel_time_matrix()
