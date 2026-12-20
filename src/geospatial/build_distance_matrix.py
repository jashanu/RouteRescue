
from pathlib import Path
import pandas as pd
import numpy as np

from pyproj import Geod


def build_distance_matrix():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    input_file = processed_dir / "district_locations.csv"

    print("\n========== LOADING DISTRICT LOCATIONS ==========")

    locations = pd.read_csv(input_file)

    locations = (
        locations.sort_values("district_id")
        .reset_index(drop=True)
    )

    number_of_locations = len(locations)

    print(f"Geographic locations: {number_of_locations}")

    assert locations["district_id"].is_unique

    assert locations[
        ["latitude", "longitude"]
    ].notna().all().all()

    assert locations["latitude"].between(-90, 90).all()
    assert locations["longitude"].between(-180, 180).all()

    district_ids = locations["district_id"].to_numpy()

    latitudes = locations["latitude"].to_numpy()

    longitudes = locations["longitude"].to_numpy()

    print("\n========== INITIALIZING DISTANCE MATRIX ==========")

    distance_matrix = np.zeros(
        (
            number_of_locations,
            number_of_locations
        ),
        dtype=float
    )

    geod = Geod(ellps="WGS84")

    print(
        f"Matrix dimensions: "
        f"{number_of_locations} x {number_of_locations}"
    )

    print(
        f"Origin-destination combinations: "
        f"{number_of_locations ** 2:,}"
    )

    print("\n========== CALCULATING GEODESIC DISTANCES ==========")

    for i in range(number_of_locations):

        origin_longitudes = np.full(
            number_of_locations,
            longitudes[i]
        )

        origin_latitudes = np.full(
            number_of_locations,
            latitudes[i]
        )

        _, _, distances_metres = geod.inv(
            origin_longitudes,
            origin_latitudes,
            longitudes,
            latitudes
        )

        distance_matrix[i, :] = (
            distances_metres / 1000
        )

    np.fill_diagonal(distance_matrix, 0)

    print("\n========== VALIDATING DISTANCE MATRIX ==========")

    symmetric = np.allclose(
        distance_matrix,
        distance_matrix.T
    )

    zero_diagonal = np.allclose(
        np.diag(distance_matrix),
        0
    )

    negative_distances = (
        distance_matrix < 0
    ).sum()

    missing_distances = (
        np.isnan(distance_matrix).sum()
    )

    print(f"Symmetric matrix: {symmetric}")

    print(f"Zero diagonal: {zero_diagonal}")

    print(f"Negative distances: {negative_distances}")

    print(f"Missing distances: {missing_distances}")

    assert symmetric
    assert zero_diagonal
    assert negative_distances == 0
    assert missing_distances == 0
    assert np.isfinite(distance_matrix).all()

    print("\n========== DISTANCE STATISTICS ==========")

    off_diagonal = distance_matrix[
        ~np.eye(number_of_locations, dtype=bool)
    ]

    print(
        f"Minimum distance: "
        f"{off_diagonal.min():.3f} km"
    )

    print(
        f"Maximum distance: "
        f"{off_diagonal.max():.3f} km"
    )

    print(
        f"Average distance: "
        f"{off_diagonal.mean():.3f} km"
    )

    print(
        f"Median distance: "
        f"{np.median(off_diagonal):.3f} km"
    )

    print(
        f"95th percentile distance: "
        f"{np.percentile(off_diagonal, 95):.3f} km"
    )

    print("\n========== CREATING DISTANCE DATAFRAME ==========")

    distance_df = pd.DataFrame(
        distance_matrix,
        index=district_ids,
        columns=district_ids
    )

    distance_df.index.name = "origin_district"

    distance_df.columns.name = "destination_district"

    print("\nSample distance matrix (km):")

    print(
        distance_df.iloc[:10, :10]
        .round(3)
        .to_string()
    )

    print("\n========== CREATING LONG-FORM DISTANCE DATA ==========")

    distance_records = []

    for i in range(number_of_locations):

        for j in range(number_of_locations):

            distance_records.append({
                "origin_district": district_ids[i],
                "destination_district": district_ids[j],
                "distance_km": distance_matrix[i, j]
            })

    distance_long = pd.DataFrame(distance_records)

    different_locations = distance_long.loc[
        distance_long["origin_district"]
        != distance_long["destination_district"]
    ]

    unique_pairs = different_locations.loc[
        different_locations["origin_district"]
        < different_locations["destination_district"]
    ]

    print("\n========== CLOSEST DISTRICT PAIRS ==========")

    print(
        unique_pairs.nsmallest(10, "distance_km")
        .round(3)
        .to_string(index=False)
    )

    print("\n========== FARTHEST DISTRICT PAIRS ==========")

    print(
        unique_pairs.nlargest(10, "distance_km")
        .round(3)
        .to_string(index=False)
    )

    print("\n========== SAVING OUTPUTS ==========")

    matrix_file = (
        processed_dir / "district_distance_matrix.csv"
    )

    distance_df.to_csv(
        matrix_file,
        float_format="%.6f"
    )

    long_file = (
        processed_dir / "district_distances.parquet"
    )

    distance_long.to_parquet(
        long_file,
        index=False
    )

    numpy_file = (
        processed_dir / "district_distance_matrix.npy"
    )

    np.save(
        numpy_file,
        distance_matrix
    )

    ids_file = (
        processed_dir / "district_distance_ids.npy"
    )

    np.save(
        ids_file,
        district_ids
    )

    print(f"Distance matrix: {matrix_file}")

    print(f"Long-form distances: {long_file}")

    print(f"NumPy matrix: {numpy_file}")

    print(f"District ID order: {ids_file}")

    print(f"Total distance records: {len(distance_long):,}")

    print("\n========== DISTANCE MATRIX COMPLETE ==========")


if __name__ == "__main__":
    build_distance_matrix()
