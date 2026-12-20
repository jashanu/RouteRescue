
from pathlib import Path
import json
import time

import numpy as np
import pandas as pd

from ortools.sat.python import cp_model


# Configurable simulation parameters

NUMBER_OF_AMBULANCES = 10

COVERAGE_THRESHOLD_MINUTES = 15

DEMAND_COLUMN = "predicted_district_demand"

SCENARIO_DATETIME = "2018-07-02 14:00:00"

DEMAND_SCALE = 10000

SOLVER_TIME_LIMIT_SECONDS = 60


def optimize_ambulance_allocation():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    output_dir = project_root / "outputs" / "optimization"

    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING GEOGRAPHIC DATA ==========")

    locations = pd.read_csv(
        processed_dir / "district_locations.csv"
    )

    district_ids = np.load(
        processed_dir / "district_distance_ids.npy"
    )

    travel_times = np.load(
        processed_dir / "district_travel_time_matrix.npy"
    )

    locations = (
        locations.set_index("district_id")
        .loc[district_ids]
        .reset_index()
    )

    number_of_regions = len(locations)

    assert travel_times.shape == (
        number_of_regions,
        number_of_regions
    )

    assert np.isfinite(travel_times).all()

    assert (travel_times >= 0).all()

    print(f"Demand regions: {number_of_regions}")

    print("\n========== LOADING DEMAND FORECASTS ==========")

    forecasts = pd.read_parquet(
        processed_dir / "district_test_predictions.parquet"
    )

    forecasts["datetime"] = pd.to_datetime(
        forecasts["datetime"]
    )

    scenario_datetime = pd.Timestamp(
        SCENARIO_DATETIME
    )

    scenario = forecasts.loc[
        forecasts["datetime"] == scenario_datetime
    ].copy()

    if scenario.empty:

        raise ValueError(
            f"No forecasts available for "
            f"{scenario_datetime}"
        )

    assert scenario["district_id"].is_unique

    scenario = (
        scenario.set_index("district_id")
        .loc[district_ids]
        .reset_index()
    )

    demand = scenario[DEMAND_COLUMN].to_numpy(
        dtype=float
    )

    assert len(demand) == number_of_regions

    assert np.isfinite(demand).all()

    assert (demand >= 0).all()

    total_demand = demand.sum()

    assert total_demand > 0

    print(f"Scenario datetime: {scenario_datetime}")

    print(f"Demand source: {DEMAND_COLUMN}")

    print(f"Total predicted demand: {total_demand:.2f}")

    print("\n========== SELECTING CANDIDATE LOCATIONS ==========")

    candidate_indices = np.flatnonzero(
        locations["region_type"]
        .eq("Community District")
        .to_numpy()
    )

    number_of_candidates = len(candidate_indices)

    print(
        f"Candidate locations: "
        f"{number_of_candidates}"
    )

    print(
        f"Excluded Joint Interest Areas: "
        f"{number_of_regions - number_of_candidates}"
    )

    assert 0 < NUMBER_OF_AMBULANCES <= number_of_candidates

    print("\n========== BUILDING COVERAGE MATRIX ==========")

    coverage_matrix = (
        travel_times[candidate_indices, :]
        <= COVERAGE_THRESHOLD_MINUTES
    )

    print(
        f"Coverage matrix dimensions: "
        f"{coverage_matrix.shape}"
    )

    print(
        f"Coverage threshold: "
        f"{COVERAGE_THRESHOLD_MINUTES} minutes"
    )

    print(
        f"Available ambulances: "
        f"{NUMBER_OF_AMBULANCES}"
    )

    print("\n========== INITIALIZING OPTIMIZATION MODEL ==========")

    model = cp_model.CpModel()

    # x[j] indicates whether a candidate is selected.

    x = [
        model.NewBoolVar(f"location_{j}")
        for j in range(number_of_candidates)
    ]

    # y[i] indicates whether a demand region is covered.

    y = [
        model.NewBoolVar(f"covered_{i}")
        for i in range(number_of_regions)
    ]

    print("\n========== ADDING RESOURCE CONSTRAINT ==========")

    model.Add(
        sum(x) == NUMBER_OF_AMBULANCES
    )

    print("\n========== ADDING COVERAGE CONSTRAINTS ==========")

    for i in range(number_of_regions):

        covering_candidates = np.flatnonzero(
            coverage_matrix[:, i]
        )

        if len(covering_candidates) == 0:

            model.Add(y[i] == 0)

        else:

            selected_covering = [
                x[int(j)]
                for j in covering_candidates
            ]

            model.Add(
                y[i] <= sum(selected_covering)
            )

            for selected in selected_covering:

                model.Add(y[i] >= selected)

    print("\n========== DEFINING OBJECTIVE FUNCTION ==========")

    # CP-SAT requires integer objective coefficients.
    # Scale fractional demand to preserve precision.

    scaled_demand = np.rint(
        demand * DEMAND_SCALE
    ).astype(np.int64)

    model.Maximize(
        sum(
            int(scaled_demand[i]) * y[i]
            for i in range(number_of_regions)
        )
    )

    print("\n========== SOLVING OPTIMIZATION PROBLEM ==========")

    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = (
        SOLVER_TIME_LIMIT_SECONDS
    )

    solver.parameters.num_search_workers = 8

    solver.parameters.random_seed = 42

    start_time = time.perf_counter()

    status = solver.Solve(model)

    solving_time = (
        time.perf_counter() - start_time
    )

    status_name = solver.StatusName(status)

    print(f"Solver status: {status_name}")

    print(f"Solving time: {solving_time:.4f} seconds")

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE
    ):

        raise RuntimeError(
            "No feasible allocation was found."
        )

    print("\n========== EXTRACTING SELECTED LOCATIONS ==========")

    selected_candidate_positions = [
        j
        for j in range(number_of_candidates)
        if solver.Value(x[j]) == 1
    ]

    selected_indices = candidate_indices[
        selected_candidate_positions
    ]

    assert len(selected_indices) == NUMBER_OF_AMBULANCES

    selected_locations = locations.iloc[
        selected_indices
    ].copy()

    selected_locations["ambulances"] = 1

    selected_locations["predicted_local_demand"] = (
        demand[selected_indices]
    )

    print(
        selected_locations[
            [
                "district_id",
                "district_borough",
                "ambulances",
                "predicted_local_demand"
            ]
        ]
        .round(4)
        .to_string(index=False)
    )

    print("\n========== CALCULATING OPTIMIZED COVERAGE ==========")

    selected_travel_times = travel_times[
        selected_indices, :
    ]

    nearest_travel_times = (
        selected_travel_times.min(axis=0)
    )

    nearest_positions = (
        selected_travel_times.argmin(axis=0)
    )

    nearest_district_ids = district_ids[
        selected_indices[nearest_positions]
    ]

    covered = (
        nearest_travel_times
        <= COVERAGE_THRESHOLD_MINUTES
    )

    solver_covered = np.array([
        bool(solver.Value(variable))
        for variable in y
    ])

    assert np.array_equal(
        covered,
        solver_covered
    )

    covered_demand = demand[covered].sum()

    uncovered_demand = demand[~covered].sum()

    demand_coverage_percentage = (
        covered_demand / total_demand * 100
    )

    geographic_coverage_percentage = (
        covered.mean() * 100
    )

    weighted_travel_time = np.average(
        nearest_travel_times,
        weights=demand
    )

    print(f"Total demand: {total_demand:.2f}")

    print(f"Covered demand: {covered_demand:.2f}")

    print(f"Uncovered demand: {uncovered_demand:.2f}")

    print(
        f"Demand coverage: "
        f"{demand_coverage_percentage:.2f}%"
    )

    print(
        f"Covered regions: "
        f"{covered.sum()} / {number_of_regions}"
    )

    print(
        f"Geographic coverage: "
        f"{geographic_coverage_percentage:.2f}%"
    )

    print(
        f"Demand-weighted nearest travel time: "
        f"{weighted_travel_time:.2f} minutes"
    )

    print("\n========== BUILDING REGION RESULTS ==========")

    region_results = locations[
        [
            "district_id",
            "district_borough",
            "region_type",
            "latitude",
            "longitude"
        ]
    ].copy()

    region_results["predicted_demand"] = demand

    region_results["covered"] = covered

    region_results["nearest_selected_district"] = (
        nearest_district_ids
    )

    region_results["nearest_travel_minutes"] = (
        nearest_travel_times
    )

    region_results["covered_demand"] = np.where(
        covered,
        demand,
        0
    )

    region_results["uncovered_demand"] = np.where(
        covered,
        0,
        demand
    )

    region_results["selected_location"] = (
        region_results["district_id"]
        .isin(selected_locations["district_id"])
    )

    print("\n========== BOROUGH COVERAGE SUMMARY ==========")

    borough_summary = (
        region_results.groupby("district_borough")
        .agg(
            total_demand=("predicted_demand", "sum"),
            covered_demand=("covered_demand", "sum"),
            total_regions=("district_id", "size"),
            covered_regions=("covered", "sum"),
            selected_locations=("selected_location", "sum")
        )
        .reset_index()
    )

    borough_summary["coverage_percentage"] = (
        borough_summary["covered_demand"]
        / borough_summary["total_demand"]
        * 100
    )

    print(
        borough_summary.round(2)
        .to_string(index=False)
    )

    print("\n========== EVALUATING ACTUAL HISTORICAL DEMAND ==========")

    actual_demand = scenario[
        "actual_district_demand"
    ].to_numpy(dtype=float)

    actual_total = actual_demand.sum()

    actual_covered = actual_demand[covered].sum()

    actual_coverage_percentage = (
        actual_covered / actual_total * 100
        if actual_total > 0
        else None
    )

    print(f"Actual historical demand: {actual_total:.0f}")

    print(f"Covered historical demand: {actual_covered:.0f}")

    if actual_coverage_percentage is not None:

        print(
            f"Historical demand coverage: "
            f"{actual_coverage_percentage:.2f}%"
        )

    region_results["actual_demand"] = actual_demand

    print("\n========== SAVING OPTIMIZATION RESULTS ==========")

    selected_locations.to_csv(
        output_dir / "selected_ambulance_locations.csv",
        index=False
    )

    region_results.to_csv(
        output_dir / "optimized_region_coverage.csv",
        index=False
    )

    borough_summary.to_csv(
        output_dir / "optimized_borough_coverage.csv",
        index=False
    )

    summary = {
        "scenario_datetime": str(scenario_datetime),
        "demand_source": DEMAND_COLUMN,
        "solver_status": status_name,
        "solving_time_seconds": solving_time,
        "number_of_ambulances": NUMBER_OF_AMBULANCES,
        "number_of_candidates": number_of_candidates,
        "number_of_regions": number_of_regions,
        "coverage_threshold_minutes": COVERAGE_THRESHOLD_MINUTES,
        "total_predicted_demand": float(total_demand),
        "covered_predicted_demand": float(covered_demand),
        "uncovered_predicted_demand": float(uncovered_demand),
        "predicted_demand_coverage_percentage": float(
            demand_coverage_percentage
        ),
        "actual_historical_demand_coverage_percentage": (
            float(actual_coverage_percentage)
            if actual_coverage_percentage is not None
            else None
        ),
        "covered_regions": int(covered.sum()),
        "geographic_coverage_percentage": float(
            geographic_coverage_percentage
        ),
        "weighted_nearest_travel_minutes": float(
            weighted_travel_time
        ),
        "scaled_objective_value": solver.ObjectiveValue(),
        "scaled_objective_bound": solver.BestObjectiveBound(),
        "demand_scale": DEMAND_SCALE,
        "selected_district_ids": [
            int(value)
            for value in selected_locations["district_id"]
        ],
        "intended_use": "Historical planning simulation only"
    }

    with open(
        output_dir / "optimization_summary.json",
        "w"
    ) as file:

        json.dump(summary, file, indent=4)

    print(f"Results directory: {output_dir}")

    print("\n========== OPTIMIZATION COMPLETE ==========")


if __name__ == "__main__":
    optimize_ambulance_allocation()
