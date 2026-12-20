
from pathlib import Path
from itertools import product
import json
import time

import numpy as np
import pandas as pd

from allocation_engine import (
    optimize_allocation,
    greedy_allocation,
    demand_ranking_allocation,
    random_allocation,
    evaluate_allocation
)


# ==========================================
# EXPERIMENT CONFIGURATION
# ==========================================

NUMBER_OF_TEST_HOURS = 20

FLEET_SIZES = [5, 10, 20]

COVERAGE_THRESHOLDS = [10, 15, 20]

DEMAND_SOURCES = {
    "XGBoost": "predicted_district_demand",
    "Historical average": "historical_average"
}

NUMBER_OF_RANDOM_TRIALS = 50

RANDOM_SEED = 42

SOLVER_TIME_LIMIT = 1

SOLVER_WORKERS = 4


def evaluate_scenarios():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    output_dir = (
        project_root / "outputs" / "optimization"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    experiment_start = time.perf_counter()

    # ==========================================
    # LOAD GEOGRAPHIC DATA
    # ==========================================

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

    candidate_indices = np.flatnonzero(
        locations["region_type"]
        .eq("Community District")
        .to_numpy()
    )

    assert travel_times.shape == (
        len(district_ids),
        len(district_ids)
    )

    assert np.isfinite(travel_times).all()

    assert (travel_times >= 0).all()

    print(f"Demand regions: {len(district_ids)}")

    print(
        f"Candidate locations: "
        f"{len(candidate_indices)}"
    )

    # ==========================================
    # LOAD DISTRICT FORECASTS
    # ==========================================

    print("\n========== LOADING DISTRICT FORECASTS ==========")

    forecasts = pd.read_parquet(
        processed_dir / "district_test_predictions.parquet"
    )

    forecasts["datetime"] = pd.to_datetime(
        forecasts["datetime"]
    )

    assert not forecasts.duplicated(
        ["datetime", "district_id"]
    ).any()

    print(f"District forecasts: {len(forecasts):,}")

    available_hours = (
        forecasts["datetime"]
        .drop_duplicates()
        .sort_values()
        .to_numpy()
    )

    print(
        f"Available historical hours: "
        f"{len(available_hours):,}"
    )

    # ==========================================
    # SAMPLE HISTORICAL TEST HOURS
    # ==========================================

    print("\n========== SAMPLING TEST HOURS ==========")

    rng = np.random.default_rng(RANDOM_SEED)

    sampled_hours = np.sort(
        rng.choice(
            available_hours,
            size=NUMBER_OF_TEST_HOURS,
            replace=False
        )
    )

    sampled_forecasts = forecasts.loc[
        forecasts["datetime"].isin(sampled_hours)
    ].copy()

    grouped_forecasts = {
        pd.Timestamp(datetime): group
        for datetime, group in
        sampled_forecasts.groupby("datetime")
    }

    print(f"Sampled hours: {len(sampled_hours)}")

    print(f"First sampled hour: {sampled_hours[0]}")

    print(f"Last sampled hour: {sampled_hours[-1]}")

    configurations = list(
        product(
            FLEET_SIZES,
            COVERAGE_THRESHOLDS
        )
    )

    total_scenarios = (
        len(sampled_hours)
        * len(configurations)
        * len(DEMAND_SOURCES)
    )

    print("\n========== EXPERIMENT CONFIGURATION ==========")

    print(f"Fleet sizes: {FLEET_SIZES}")

    print(f"Thresholds: {COVERAGE_THRESHOLDS}")

    print(f"Demand sources: {list(DEMAND_SOURCES)}")

    print(f"Total scenarios: {total_scenarios:,}")

    print(
        f"Random trials per scenario: "
        f"{NUMBER_OF_RANDOM_TRIALS}"
    )

    print(
        f"Solver time limit: "
        f"{SOLVER_TIME_LIMIT} second(s)"
    )

    results = []

    completed = 0

    # ==========================================
    # RUN SCENARIO EVALUATION
    # ==========================================

    print("\n========== RUNNING SCENARIO EVALUATION ==========")

    for hour_number, datetime in enumerate(
        sampled_hours,
        start=1
    ):

        datetime = pd.Timestamp(datetime)

        scenario = (
            grouped_forecasts[datetime]
            .set_index("district_id")
            .loc[district_ids]
            .reset_index()
        )

        actual_demand = scenario[
            "actual_district_demand"
        ].to_numpy(dtype=float)

        xgboost_demand = scenario[
            "predicted_district_demand"
        ].to_numpy(dtype=float)

        historical_demand = scenario[
            "historical_average"
        ].to_numpy(dtype=float)

        for fleet_size, threshold in configurations:

            # Use identical random allocations for both
            # demand estimation methods.

            random_selections = [
                random_allocation(
                    candidate_indices,
                    fleet_size,
                    rng
                )
                for _ in range(NUMBER_OF_RANDOM_TRIALS)
            ]

            for source_name, source_column in (
                DEMAND_SOURCES.items()
            ):

                planning_demand = scenario[
                    source_column
                ].to_numpy(dtype=float)

                scenario_id = (
                    f"{datetime.isoformat()}_"
                    f"{fleet_size}_{threshold}_"
                    f"{source_name}"
                )

                base_record = {
                    "scenario_id": scenario_id,
                    "datetime": datetime,
                    "hour": datetime.hour,
                    "day_of_week": datetime.day_of_week,
                    "fleet_size": fleet_size,
                    "threshold_minutes": threshold,
                    "demand_source": source_name
                }

                def record_strategy(
                    strategy,
                    selected_indices,
                    execution_time,
                    solver_status=None,
                    optimality_gap=None
                ):

                    metrics = evaluate_allocation(
                        selected_indices,
                        travel_times,
                        planning_demand,
                        actual_demand,
                        threshold
                    )

                    results.append({
                        **base_record,
                        "strategy": strategy,
                        **metrics,
                        "execution_time_seconds": (
                            execution_time
                        ),
                        "solver_status": solver_status,
                        "optimality_gap_percentage": (
                            optimality_gap
                        ),
                        "selected_district_ids": json.dumps(
                            district_ids[
                                selected_indices
                            ].tolist()
                        )
                    })

                # ==================================
                # STRATEGY 1: RANDOM ALLOCATION
                # ==================================

                start = time.perf_counter()

                random_metrics = [
                    evaluate_allocation(
                        selected,
                        travel_times,
                        planning_demand,
                        actual_demand,
                        threshold
                    )
                    for selected in random_selections
                ]

                random_elapsed = (
                    time.perf_counter() - start
                )

                random_df = pd.DataFrame(
                    random_metrics
                )

                results.append({
                    **base_record,
                    "strategy": "Random allocation",
                    **random_df.mean().to_dict(),
                    "execution_time_seconds": (
                        random_elapsed
                        / NUMBER_OF_RANDOM_TRIALS
                    ),
                    "solver_status": None,
                    "optimality_gap_percentage": None,
                    "selected_district_ids": None
                })

                # ==================================
                # STRATEGY 2: HISTORICAL RANKING
                # ==================================

                start = time.perf_counter()

                historical_selected = (
                    demand_ranking_allocation(
                        candidate_indices,
                        historical_demand,
                        fleet_size
                    )
                )

                elapsed = time.perf_counter() - start

                record_strategy(
                    "Historical demand ranking",
                    historical_selected,
                    elapsed
                )

                # ==================================
                # STRATEGY 3: XGBOOST RANKING
                # ==================================

                start = time.perf_counter()

                predicted_selected = (
                    demand_ranking_allocation(
                        candidate_indices,
                        xgboost_demand,
                        fleet_size
                    )
                )

                elapsed = time.perf_counter() - start

                record_strategy(
                    "XGBoost demand ranking",
                    predicted_selected,
                    elapsed
                )

                # ==================================
                # STRATEGY 4: GREEDY COVERAGE
                # ==================================

                start = time.perf_counter()

                greedy_selected = greedy_allocation(
                    candidate_indices,
                    travel_times,
                    planning_demand,
                    fleet_size,
                    threshold
                )

                elapsed = time.perf_counter() - start

                record_strategy(
                    "Greedy coverage",
                    greedy_selected,
                    elapsed
                )

                # ==================================
                # STRATEGY 5: OR-TOOLS OPTIMIZATION
                # ==================================

                try:

                    optimized = optimize_allocation(
                        candidate_indices,
                        travel_times,
                        planning_demand,
                        fleet_size,
                        threshold,
                        time_limit=SOLVER_TIME_LIMIT,
                        workers=SOLVER_WORKERS
                    )

                    record_strategy(
                        "OR-Tools optimization",
                        optimized["selected_indices"],
                        optimized["execution_time_seconds"],
                        optimized["solver_status"],
                        optimized["optimality_gap_percentage"]
                    )

                except RuntimeError as error:

                    # A short solver time limit can expire
                    # before a feasible solution is found.
                    # Record the failure without stopping
                    # the entire experiment.

                    print(
                        f"\nSolver warning: {scenario_id}: "
                        f"{error}",
                        flush=True
                    )

                    results.append({
                        **base_record,
                        "strategy": "OR-Tools optimization",
                        "solver_status": "NO_SOLUTION",
                        "optimality_gap_percentage": np.nan,
                        "selected_district_ids": None
                    })

                completed += 1

        # ==========================================
        # DISPLAY PROGRESS
        # ==========================================

        elapsed = (
            time.perf_counter() - experiment_start
        )

        percentage = (
            completed / total_scenarios * 100
        )

        remaining = (
            elapsed / completed
            * (total_scenarios - completed)
        )

        print(
            f"Hours: {hour_number}/{NUMBER_OF_TEST_HOURS} | "
            f"Scenarios: {completed}/{total_scenarios} | "
            f"Progress: {percentage:.1f}% | "
            f"Elapsed: {elapsed / 60:.2f} min | "
            f"Remaining estimate: {remaining / 60:.2f} min",
            flush=True
        )

        # Save a checkpoint after every five hours.

        if hour_number % 5 == 0:

            pd.DataFrame(results).to_parquet(
                output_dir / "scenario_evaluation_checkpoint.parquet",
                index=False
            )

    # ==========================================
    # VALIDATE EXPERIMENT RESULTS
    # ==========================================

    print("\n========== VALIDATING EXPERIMENT RESULTS ==========")

    results_df = pd.DataFrame(results)

    expected_rows = total_scenarios * 5

    assert len(results_df) == expected_rows

    assert not results_df.duplicated(
        ["scenario_id", "strategy"]
    ).any()

    assert results_df[
        "predicted_coverage_percentage"
    ].dropna().between(0, 100.000001).all()

    assert results_df[
        "actual_coverage_percentage"
    ].dropna().between(0, 100.000001).all()

    print(f"Expected evaluations: {expected_rows:,}")

    print(f"Actual evaluations: {len(results_df):,}")

    print("Validation: PASSED")

    # ==========================================
    # SOLVER STATUS SUMMARY
    # ==========================================

    print("\n========== SOLVER STATUS SUMMARY ==========")

    optimized_df = results_df.loc[
        results_df["strategy"]
        == "OR-Tools optimization"
    ].copy()

    print(
        optimized_df["solver_status"]
        .value_counts()
        .to_string()
    )

    optimal_percentage = (
        optimized_df["solver_status"]
        .eq("OPTIMAL")
        .mean() * 100
    )

    successful_percentage = (
        optimized_df["solver_status"]
        .isin(["OPTIMAL", "FEASIBLE"])
        .mean() * 100
    )

    print(
        f"Proven optimal solutions: "
        f"{optimal_percentage:.2f}%"
    )

    print(
        f"Successful solver runs: "
        f"{successful_percentage:.2f}%"
    )

    print(
        f"Mean optimality gap: "
        f"{optimized_df['optimality_gap_percentage'].mean():.4f}%"
    )

    # Keep only scenarios where the solver returned
    # a solution for fair strategy comparisons.

    successful_scenarios = optimized_df.loc[
        optimized_df["solver_status"].isin(
            ["OPTIMAL", "FEASIBLE"]
        ),
        "scenario_id"
    ]

    analysis_df = results_df.loc[
        results_df["scenario_id"].isin(
            successful_scenarios
        )
    ].copy()

    if analysis_df.empty:

        results_df.to_parquet(
            output_dir / "scenario_evaluation_results.parquet",
            index=False
        )

        raise RuntimeError(
            "No successful optimization scenarios. "
            "Increase SOLVER_TIME_LIMIT."
        )

    # ==========================================
    # OVERALL STRATEGY PERFORMANCE
    # ==========================================

    print("\n========== OVERALL STRATEGY PERFORMANCE ==========")

    overall_summary = (
        analysis_df.groupby(
            ["demand_source", "strategy"]
        )
        .agg(
            mean_predicted_coverage=(
                "predicted_coverage_percentage",
                "mean"
            ),
            mean_actual_coverage=(
                "actual_coverage_percentage",
                "mean"
            ),
            std_actual_coverage=(
                "actual_coverage_percentage",
                "std"
            ),
            mean_covered_regions=(
                "covered_regions",
                "mean"
            ),
            mean_weighted_travel_minutes=(
                "weighted_travel_minutes",
                "mean"
            ),
            mean_execution_seconds=(
                "execution_time_seconds",
                "mean"
            ),
            total_actual_demand=(
                "actual_total_demand",
                "sum"
            ),
            total_actual_covered=(
                "actual_covered_demand",
                "sum"
            ),
            evaluations=("scenario_id", "size")
        )
        .reset_index()
    )

    overall_summary["incident_weighted_actual_coverage"] = (
        overall_summary["total_actual_covered"]
        / overall_summary["total_actual_demand"]
        * 100
    )

    print(
        overall_summary[
            [
                "demand_source",
                "strategy",
                "mean_predicted_coverage",
                "mean_actual_coverage",
                "mean_weighted_travel_minutes",
                "mean_execution_seconds"
            ]
        ].round(4).to_string(index=False)
    )

    # ==========================================
    # FLEET SIZE AND THRESHOLD ANALYSIS
    # ==========================================

    print("\n========== FLEET SIZE AND THRESHOLD ANALYSIS ==========")

    configuration_summary = (
        analysis_df.groupby(
            [
                "demand_source",
                "strategy",
                "fleet_size",
                "threshold_minutes"
            ]
        )
        .agg(
            mean_predicted_coverage=(
                "predicted_coverage_percentage",
                "mean"
            ),
            mean_actual_coverage=(
                "actual_coverage_percentage",
                "mean"
            ),
            mean_weighted_travel_minutes=(
                "weighted_travel_minutes",
                "mean"
            ),
            mean_execution_seconds=(
                "execution_time_seconds",
                "mean"
            ),
            evaluations=("scenario_id", "size")
        )
        .reset_index()
    )

    xgboost_optimized = configuration_summary.loc[
        (
            configuration_summary["demand_source"]
            == "XGBoost"
        )
        & (
            configuration_summary["strategy"]
            == "OR-Tools optimization"
        )
    ]

    coverage_table = xgboost_optimized.pivot(
        index="fleet_size",
        columns="threshold_minutes",
        values="mean_actual_coverage"
    )

    print("\nMean actual coverage (%):")

    print(coverage_table.round(2).to_string())

    # ==========================================
    # PAIRED STRATEGY COMPARISONS
    # ==========================================

    print("\n========== PAIRED STRATEGY COMPARISONS ==========")

    paired = analysis_df.pivot(
        index=[
            "datetime",
            "fleet_size",
            "threshold_minutes",
            "demand_source"
        ],
        columns="strategy",
        values="actual_coverage_percentage"
    )

    comparison_records = []

    for source_name in DEMAND_SOURCES:

        if source_name not in paired.index.get_level_values(
            "demand_source"
        ):
            continue

        source_results = paired.xs(
            source_name,
            level="demand_source"
        )

        for strategy in [
            "Random allocation",
            "Historical demand ranking",
            "XGBoost demand ranking",
            "Greedy coverage"
        ]:

            differences = (
                source_results["OR-Tools optimization"]
                - source_results[strategy]
            ).dropna()

            comparison_records.append({
                "demand_source": source_name,
                "comparison_strategy": strategy,
                "paired_evaluations": len(differences),
                "mean_actual_gain_pp": differences.mean(),
                "median_actual_gain_pp": differences.median(),
                "win_percentage": (
                    (differences > 1e-9).mean() * 100
                ),
                "tie_percentage": (
                    (differences.abs() <= 1e-9)
                    .mean() * 100
                ),
                "loss_percentage": (
                    (differences < -1e-9).mean() * 100
                )
            })

    comparison_summary = pd.DataFrame(
        comparison_records
    )

    print(
        comparison_summary.round(4)
        .to_string(index=False)
    )

    # ==========================================
    # DEMAND SOURCE COMPARISON
    # ==========================================

    print("\n========== DEMAND SOURCE COMPARISON ==========")

    source_comparison = optimized_df.pivot(
        index=[
            "datetime",
            "fleet_size",
            "threshold_minutes"
        ],
        columns="demand_source",
        values="actual_coverage_percentage"
    )

    source_comparison = source_comparison.reindex(
        columns=["XGBoost", "Historical average"]
    ).dropna()

    source_comparison["xgboost_gain_pp"] = (
        source_comparison["XGBoost"]
        - source_comparison["Historical average"]
    )

    print(
        f"Matched demand-source comparisons: "
        f"{len(source_comparison)}"
    )

    print(
        f"XGBoost mean actual coverage: "
        f"{source_comparison['XGBoost'].mean():.2f}%"
    )

    print(
        f"Historical mean actual coverage: "
        f"{source_comparison['Historical average'].mean():.2f}%"
    )

    print(
        f"Mean XGBoost coverage gain: "
        f"{source_comparison['xgboost_gain_pp'].mean():+.2f} pp"
    )

    # ==========================================
    # SAVE EXPERIMENT RESULTS
    # ==========================================

    print("\n========== SAVING EXPERIMENT RESULTS ==========")

    results_df.to_parquet(
        output_dir / "scenario_evaluation_results.parquet",
        index=False
    )

    overall_summary.to_csv(
        output_dir / "scenario_strategy_summary.csv",
        index=False
    )

    configuration_summary.to_csv(
        output_dir / "scenario_configuration_summary.csv",
        index=False
    )

    comparison_summary.to_csv(
        output_dir / "scenario_paired_comparisons.csv",
        index=False
    )

    source_comparison.reset_index().to_csv(
        output_dir / "scenario_demand_source_comparison.csv",
        index=False
    )

    pd.DataFrame({
        "datetime": sampled_hours
    }).to_csv(
        output_dir / "sampled_test_hours.csv",
        index=False
    )

    total_elapsed = (
        time.perf_counter() - experiment_start
    )

    experiment_summary = {
        "sampled_hours": NUMBER_OF_TEST_HOURS,
        "fleet_sizes": FLEET_SIZES,
        "coverage_thresholds": COVERAGE_THRESHOLDS,
        "demand_sources": list(DEMAND_SOURCES),
        "random_trials_per_scenario": NUMBER_OF_RANDOM_TRIALS,
        "random_seed": RANDOM_SEED,
        "solver_time_limit_seconds": SOLVER_TIME_LIMIT,
        "solver_workers": SOLVER_WORKERS,
        "total_scenarios": total_scenarios,
        "total_evaluations": len(results_df),
        "successful_scenarios": len(successful_scenarios),
        "successful_solution_percentage": float(
            successful_percentage
        ),
        "optimal_solution_percentage": float(
            optimal_percentage
        ),
        "execution_time_seconds": total_elapsed,
        "intended_use": "Historical planning simulation only"
    }

    with open(
        output_dir / "scenario_experiment_summary.json",
        "w"
    ) as file:

        json.dump(
            experiment_summary,
            file,
            indent=4
        )

    checkpoint = (
        output_dir / "scenario_evaluation_checkpoint.parquet"
    )

    if checkpoint.exists():
        checkpoint.unlink()

    print(f"Results directory: {output_dir}")

    print(
        f"Total execution time: "
        f"{total_elapsed / 60:.2f} minutes"
    )

    print("\n========== SCENARIO EVALUATION COMPLETE ==========")


if __name__ == "__main__":
    evaluate_scenarios()
