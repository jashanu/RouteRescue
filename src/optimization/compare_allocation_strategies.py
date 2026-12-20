
from pathlib import Path
import json
import time

import numpy as np
import pandas as pd


NUMBER_OF_RANDOM_TRIALS = 1000

RANDOM_SEED = 42


def evaluate_allocation(
    selected_indices,
    travel_times,
    predicted_demand,
    actual_demand,
    threshold
):

    nearest_times = travel_times[
        selected_indices, :
    ].min(axis=0)

    covered = nearest_times <= threshold

    predicted_total = predicted_demand.sum()

    actual_total = actual_demand.sum()

    return {
        "predicted_covered_demand": (
            predicted_demand[covered].sum()
        ),
        "predicted_coverage_percentage": (
            predicted_demand[covered].sum()
            / predicted_total * 100
        ),
        "actual_covered_demand": (
            actual_demand[covered].sum()
        ),
        "actual_coverage_percentage": (
            actual_demand[covered].sum()
            / actual_total * 100
            if actual_total > 0
            else np.nan
        ),
        "covered_regions": int(covered.sum()),
        "geographic_coverage_percentage": (
            covered.mean() * 100
        ),
        "weighted_travel_minutes": np.average(
            nearest_times,
            weights=predicted_demand
        )
    }


def greedy_allocation(
    candidate_indices,
    travel_times,
    demand,
    number_of_ambulances,
    threshold
):

    selected = []

    remaining = list(candidate_indices)

    covered = np.zeros(
        len(demand),
        dtype=bool
    )

    for step in range(number_of_ambulances):

        best_candidate = None

        best_gain = -1

        for candidate in remaining:

            candidate_coverage = (
                travel_times[candidate, :]
                <= threshold
            )

            newly_covered = (
                candidate_coverage & ~covered
            )

            gain = demand[newly_covered].sum()

            if gain > best_gain:

                best_gain = gain

                best_candidate = candidate

        selected.append(best_candidate)

        remaining.remove(best_candidate)

        covered |= (
            travel_times[best_candidate, :]
            <= threshold
        )

        print(
            f"Greedy step {step + 1}: "
            f"additional demand covered = "
            f"{best_gain:.4f}"
        )

    return np.array(selected, dtype=int)


def compare_allocation_strategies():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    output_dir = (
        project_root / "outputs" / "optimization"
    )

    print("\n========== LOADING OPTIMIZATION SCENARIO ==========")

    with open(
        output_dir / "optimization_summary.json"
    ) as file:

        summary = json.load(file)

    scenario_datetime = pd.Timestamp(
        summary["scenario_datetime"]
    )

    number_of_ambulances = summary[
        "number_of_ambulances"
    ]

    threshold = summary[
        "coverage_threshold_minutes"
    ]

    demand_column = summary["demand_source"]

    print(f"Scenario datetime: {scenario_datetime}")

    print(f"Available ambulances: {number_of_ambulances}")

    print(f"Coverage threshold: {threshold} minutes")

    print(f"Demand source: {demand_column}")

    print("\n========== LOADING GEOGRAPHIC DATA ==========")

    district_ids = np.load(
        processed_dir / "district_distance_ids.npy"
    )

    travel_times = np.load(
        processed_dir / "district_travel_time_matrix.npy"
    )

    locations = pd.read_csv(
        processed_dir / "district_locations.csv"
    )

    locations = (
        locations.set_index("district_id")
        .loc[district_ids]
        .reset_index()
    )

    assert travel_times.shape == (
        len(district_ids),
        len(district_ids)
    )

    assert np.isfinite(travel_times).all()

    candidate_indices = np.flatnonzero(
        locations["region_type"]
        .eq("Community District")
        .to_numpy()
    )

    assert (
        0 < number_of_ambulances
        <= len(candidate_indices)
    )

    print(f"Demand regions: {len(district_ids)}")

    print(f"Candidate locations: {len(candidate_indices)}")

    print("\n========== LOADING SCENARIO DEMAND ==========")

    forecasts = pd.read_parquet(
        processed_dir / "district_test_predictions.parquet"
    )

    forecasts["datetime"] = pd.to_datetime(
        forecasts["datetime"]
    )

    scenario = forecasts.loc[
        forecasts["datetime"] == scenario_datetime
    ].copy()

    assert scenario["district_id"].is_unique

    scenario = (
        scenario.set_index("district_id")
        .loc[district_ids]
        .reset_index()
    )

    predicted_demand = scenario[
        demand_column
    ].to_numpy(dtype=float)

    actual_demand = scenario[
        "actual_district_demand"
    ].to_numpy(dtype=float)

    historical_demand = scenario[
        "historical_average"
    ].to_numpy(dtype=float)

    for demand in [
        predicted_demand,
        actual_demand,
        historical_demand
    ]:

        assert np.isfinite(demand).all()

        assert (demand >= 0).all()

    assert predicted_demand.sum() > 0

    print(
        f"Total predicted demand: "
        f"{predicted_demand.sum():.2f}"
    )

    print(
        f"Total actual demand: "
        f"{actual_demand.sum():.0f}"
    )

    results = []

    allocation_records = []

    def record_strategy(
        strategy_name,
        selected_indices,
        execution_time
    ):

        selected_indices = np.asarray(
            selected_indices,
            dtype=int
        )

        assert (
            len(selected_indices)
            == number_of_ambulances
        )

        assert (
            len(np.unique(selected_indices))
            == number_of_ambulances
        )

        assert np.isin(
            selected_indices,
            candidate_indices
        ).all()

        metrics = evaluate_allocation(
            selected_indices,
            travel_times,
            predicted_demand,
            actual_demand,
            threshold
        )

        results.append({
            "strategy": strategy_name,
            **metrics,
            "execution_time_seconds": execution_time
        })

        for index in selected_indices:

            allocation_records.append({
                "strategy": strategy_name,
                "district_id": int(district_ids[index]),
                "borough": locations.iloc[index][
                    "district_borough"
                ]
            })

        print(
            f"Predicted coverage: "
            f"{metrics['predicted_coverage_percentage']:.2f}%"
        )

        print(
            f"Actual coverage: "
            f"{metrics['actual_coverage_percentage']:.2f}%"
        )

        print(
            f"Selected districts: "
            f"{district_ids[selected_indices].tolist()}"
        )

    print("\n========== STRATEGY 1: RANDOM ALLOCATION ==========")

    rng = np.random.default_rng(RANDOM_SEED)

    random_results = []

    random_start = time.perf_counter()

    for trial in range(NUMBER_OF_RANDOM_TRIALS):

        selected = rng.choice(
            candidate_indices,
            size=number_of_ambulances,
            replace=False
        )

        metrics = evaluate_allocation(
            selected,
            travel_times,
            predicted_demand,
            actual_demand,
            threshold
        )

        random_results.append({
            "trial": trial + 1,
            **metrics
        })

    random_execution_time = (
        time.perf_counter() - random_start
    )

    random_df = pd.DataFrame(random_results)

    random_means = random_df.drop(
        columns="trial"
    ).mean().to_dict()

    results.append({
        "strategy": "Random allocation (mean)",
        **random_means,
        "execution_time_seconds": (
            random_execution_time
            / NUMBER_OF_RANDOM_TRIALS
        )
    })

    print(f"Random trials: {NUMBER_OF_RANDOM_TRIALS}")

    print(
        f"Average predicted coverage: "
        f"{random_df['predicted_coverage_percentage'].mean():.2f}%"
    )

    print(
        f"Minimum predicted coverage: "
        f"{random_df['predicted_coverage_percentage'].min():.2f}%"
    )

    print(
        f"Maximum predicted coverage: "
        f"{random_df['predicted_coverage_percentage'].max():.2f}%"
    )

    print(
        f"Coverage standard deviation: "
        f"{random_df['predicted_coverage_percentage'].std():.2f}"
    )

    print("\n========== STRATEGY 2: HISTORICAL DEMAND ==========")

    start = time.perf_counter()

    historical_order = np.argsort(
        -historical_demand[candidate_indices],
        kind="stable"
    )

    historical_selected = candidate_indices[
        historical_order[:number_of_ambulances]
    ]

    elapsed = time.perf_counter() - start

    record_strategy(
        "Historical demand ranking",
        historical_selected,
        elapsed
    )

    print("\n========== STRATEGY 3: PREDICTED DEMAND ==========")

    start = time.perf_counter()

    predicted_order = np.argsort(
        -predicted_demand[candidate_indices],
        kind="stable"
    )

    predicted_selected = candidate_indices[
        predicted_order[:number_of_ambulances]
    ]

    elapsed = time.perf_counter() - start

    record_strategy(
        "Predicted demand ranking",
        predicted_selected,
        elapsed
    )

    print("\n========== STRATEGY 4: GREEDY ALLOCATION ==========")

    start = time.perf_counter()

    greedy_selected = greedy_allocation(
        candidate_indices,
        travel_times,
        predicted_demand,
        number_of_ambulances,
        threshold
    )

    elapsed = time.perf_counter() - start

    record_strategy(
        "Greedy coverage",
        greedy_selected,
        elapsed
    )

    print("\n========== STRATEGY 5: OR-TOOLS OPTIMIZATION ==========")

    id_to_index = {
        int(district_id): index
        for index, district_id in enumerate(district_ids)
    }

    optimized_selected = np.array([
        id_to_index[district_id]
        for district_id in summary["selected_district_ids"]
    ])

    record_strategy(
        "OR-Tools optimization",
        optimized_selected,
        summary["solving_time_seconds"]
    )

    print("\n========== STRATEGY COMPARISON ==========")

    comparison = pd.DataFrame(results)

    comparison = comparison.sort_values(
        "predicted_coverage_percentage",
        ascending=False
    ).reset_index(drop=True)

    print(
        comparison[
            [
                "strategy",
                "predicted_coverage_percentage",
                "actual_coverage_percentage",
                "covered_regions",
                "weighted_travel_minutes",
                "execution_time_seconds"
            ]
        ].round(4).to_string(index=False)
    )

    print("\n========== VALIDATING OPTIMIZATION ==========")

    optimized_row = comparison.loc[
        comparison["strategy"]
        == "OR-Tools optimization"
    ].iloc[0]

    optimized_coverage = optimized_row[
        "predicted_coverage_percentage"
    ]

    assert np.isclose(
        optimized_coverage,
        summary["predicted_demand_coverage_percentage"]
    )

    # Account for rounding of the CP-SAT objective.

    rounding_tolerance = (
        len(district_ids)
        / summary["demand_scale"]
        / predicted_demand.sum()
        * 100
    )

    best_comparison_coverage = max(
        comparison[
            "predicted_coverage_percentage"
        ].max(),
        random_df[
            "predicted_coverage_percentage"
        ].max()
    )

    if summary["solver_status"] == "OPTIMAL":

        assert (
            optimized_coverage + rounding_tolerance
            >= best_comparison_coverage
        )

        print("Optimal solution validation: PASSED")

    else:

        print(
            "Solver returned a feasible solution; "
            "optimality is not guaranteed."
        )

    print("\n========== OPTIMIZATION IMPROVEMENTS ==========")

    comparison["optimization_gain_pp"] = (
        optimized_coverage
        - comparison["predicted_coverage_percentage"]
    )

    for _, row in comparison.iterrows():

        if row["strategy"] == "OR-Tools optimization":

            continue

        print(
            f"Compared with {row['strategy']}: "
            f"{row['optimization_gain_pp']:+.2f} "
            f"percentage points"
        )

    print("\n========== RANDOM BASELINE DISTRIBUTION ==========")

    random_percentiles = random_df[
        "predicted_coverage_percentage"
    ].quantile([
        0.05,
        0.25,
        0.50,
        0.75,
        0.95
    ])

    print(random_percentiles.round(4).to_string())

    random_percentile_rank = (
        (
            random_df["predicted_coverage_percentage"]
            <= optimized_coverage
        ).mean() * 100
    )

    print(
        f"Percentage of random allocations "
        f"matched or exceeded by optimization: "
        f"{random_percentile_rank:.2f}%"
    )

    print("\n========== SAVING COMPARISON RESULTS ==========")

    comparison.to_csv(
        output_dir / "allocation_strategy_comparison.csv",
        index=False
    )

    random_df.to_csv(
        output_dir / "random_allocation_trials.csv",
        index=False
    )

    pd.DataFrame(allocation_records).to_csv(
        output_dir / "strategy_selected_locations.csv",
        index=False
    )

    print("Saved: allocation_strategy_comparison.csv")

    print("Saved: random_allocation_trials.csv")

    print("Saved: strategy_selected_locations.csv")

    print("\n========== STRATEGY COMPARISON COMPLETE ==========")


if __name__ == "__main__":
    compare_allocation_strategies()
