
import time

import numpy as np

from ortools.sat.python import cp_model


DEMAND_SCALE = 10000


def validate_inputs(
    candidate_indices,
    travel_times,
    demand,
    fleet_size,
    threshold
):

    candidate_indices = np.asarray(
        candidate_indices,
        dtype=int
    )

    travel_times = np.asarray(
        travel_times,
        dtype=float
    )

    demand = np.asarray(
        demand,
        dtype=float
    )

    if demand.ndim != 1:
        raise ValueError("Demand must be one-dimensional.")

    number_of_regions = len(demand)

    if travel_times.shape != (
        number_of_regions,
        number_of_regions
    ):
        raise ValueError("Invalid travel-time matrix shape.")

    if not np.isfinite(travel_times).all():
        raise ValueError("Invalid travel-time values.")

    if (travel_times < 0).any():
        raise ValueError("Travel times cannot be negative.")

    if not np.isfinite(demand).all():
        raise ValueError("Invalid demand values.")

    if (demand < 0).any():
        raise ValueError("Demand cannot be negative.")

    if demand.sum() <= 0:
        raise ValueError("Total demand must be positive.")

    if candidate_indices.ndim != 1:
        raise ValueError("Candidates must be one-dimensional.")

    if len(np.unique(candidate_indices)) != len(
        candidate_indices
    ):
        raise ValueError("Duplicate candidate locations.")

    if (
        (candidate_indices < 0).any()
        or (candidate_indices >= number_of_regions).any()
    ):
        raise ValueError("Invalid candidate indices.")

    if not isinstance(fleet_size, (int, np.integer)):
        raise ValueError("Fleet size must be an integer.")

    if not 0 < fleet_size <= len(candidate_indices):
        raise ValueError("Invalid fleet size.")

    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Invalid coverage threshold.")

    return candidate_indices, travel_times, demand


def optimize_allocation(
    candidate_indices,
    travel_times,
    demand,
    fleet_size,
    threshold,
    time_limit=10,
    workers=4
):

    start = time.perf_counter()

    candidate_indices, travel_times, demand = (
        validate_inputs(
            candidate_indices,
            travel_times,
            demand,
            fleet_size,
            threshold
        )
    )

    number_of_regions = len(demand)

    number_of_candidates = len(candidate_indices)

    coverage_matrix = (
        travel_times[candidate_indices, :]
        <= threshold
    )

    model = cp_model.CpModel()

    x = [
        model.NewBoolVar(f"location_{j}")
        for j in range(number_of_candidates)
    ]

    y = [
        model.NewBoolVar(f"covered_{i}")
        for i in range(number_of_regions)
    ]

    model.Add(sum(x) == fleet_size)

    for i in range(number_of_regions):

        covering_candidates = np.flatnonzero(
            coverage_matrix[:, i]
        )

        if len(covering_candidates) == 0:

            model.Add(y[i] == 0)

        else:

            selected_variables = [
                x[int(j)]
                for j in covering_candidates
            ]

            model.AddMaxEquality(
                y[i],
                selected_variables
            )

    scaled_demand = np.rint(
        demand * DEMAND_SCALE
    ).astype(np.int64)

    model.Maximize(
        sum(
            int(scaled_demand[i]) * y[i]
            for i in range(number_of_regions)
        )
    )

    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = time_limit

    solver.parameters.num_search_workers = workers

    solver.parameters.random_seed = 42

    status = solver.Solve(model)

    status_name = solver.StatusName(status)

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE
    ):

        raise RuntimeError(
            f"Optimization failed: {status_name}"
        )

    selected_positions = [
        j
        for j in range(number_of_candidates)
        if solver.Value(x[j]) == 1
    ]

    selected_indices = candidate_indices[
        selected_positions
    ]

    assert len(selected_indices) == fleet_size

    objective_value = solver.ObjectiveValue()

    objective_bound = solver.BestObjectiveBound()

    relative_gap = (
        max(0, objective_bound - objective_value)
        / max(abs(objective_value), 1)
        * 100
    )

    return {
        "selected_indices": selected_indices,
        "solver_status": status_name,
        "execution_time_seconds": (
            time.perf_counter() - start
        ),
        "objective_value": objective_value,
        "objective_bound": objective_bound,
        "optimality_gap_percentage": relative_gap
    }


def greedy_allocation(
    candidate_indices,
    travel_times,
    demand,
    fleet_size,
    threshold
):

    candidate_indices, travel_times, demand = (
        validate_inputs(
            candidate_indices,
            travel_times,
            demand,
            fleet_size,
            threshold
        )
    )

    coverage_matrix = (
        travel_times[candidate_indices, :]
        <= threshold
    )

    covered = np.zeros(
        len(demand),
        dtype=bool
    )

    available = np.ones(
        len(candidate_indices),
        dtype=bool
    )

    selected_positions = []

    for _ in range(fleet_size):

        uncovered_demand = np.where(
            covered,
            0.0,
            demand
        )

        gains = coverage_matrix @ uncovered_demand

        gains[~available] = -np.inf

        best_position = int(np.argmax(gains))

        selected_positions.append(best_position)

        available[best_position] = False

        covered |= coverage_matrix[best_position]

    return candidate_indices[selected_positions]


def demand_ranking_allocation(
    candidate_indices,
    demand,
    fleet_size
):

    candidate_indices = np.asarray(
        candidate_indices,
        dtype=int
    )

    demand = np.asarray(
        demand,
        dtype=float
    )

    if not 0 < fleet_size <= len(candidate_indices):
        raise ValueError("Invalid fleet size.")

    order = np.argsort(
        -demand[candidate_indices],
        kind="stable"
    )

    return candidate_indices[
        order[:fleet_size]
    ]


def random_allocation(
    candidate_indices,
    fleet_size,
    rng
):

    return rng.choice(
        candidate_indices,
        size=fleet_size,
        replace=False
    )


def evaluate_allocation(
    selected_indices,
    travel_times,
    predicted_demand,
    actual_demand,
    threshold
):

    selected_indices = np.asarray(
        selected_indices,
        dtype=int
    )

    predicted_demand = np.asarray(
        predicted_demand,
        dtype=float
    )

    actual_demand = np.asarray(
        actual_demand,
        dtype=float
    )

    travel_times = np.asarray(
        travel_times,
        dtype=float
    )

    if len(selected_indices) == 0:
        raise ValueError("No selected locations.")

    if actual_demand.shape != predicted_demand.shape:
        raise ValueError("Demand arrays must have equal shapes.")

    if (
        not np.isfinite(actual_demand).all()
        or (actual_demand < 0).any()
    ):
        raise ValueError("Invalid actual demand.")

    selected_indices, travel_times, predicted_demand = (
        validate_inputs(
            selected_indices,
            travel_times,
            predicted_demand,
            len(selected_indices),
            threshold
        )
    )

    nearest_times = travel_times[
        selected_indices, :
    ].min(axis=0)

    covered = nearest_times <= threshold

    predicted_total = predicted_demand.sum()

    actual_total = actual_demand.sum()

    predicted_covered = predicted_demand[
        covered
    ].sum()

    actual_covered = actual_demand[
        covered
    ].sum()

    return {
        "predicted_total_demand": float(
            predicted_total
        ),
        "predicted_covered_demand": float(
            predicted_covered
        ),
        "predicted_coverage_percentage": float(
            predicted_covered
            / predicted_total * 100
        ),
        "actual_total_demand": float(
            actual_total
        ),
        "actual_covered_demand": float(
            actual_covered
        ),
        "actual_coverage_percentage": (
            float(
                actual_covered
                / actual_total * 100
            )
            if actual_total > 0
            else np.nan
        ),
        "covered_regions": int(
            covered.sum()
        ),
        "geographic_coverage_percentage": float(
            covered.mean() * 100
        ),
        "weighted_travel_minutes": float(
            np.average(
                nearest_times,
                weights=predicted_demand
            )
        )
    }


def run_self_test():

    print("\n========== TESTING ALLOCATION ENGINE ==========")

    travel_times = np.array([
        [3, 6, 20, 25],
        [6, 3, 18, 22],
        [20, 18, 3, 7],
        [25, 22, 7, 3]
    ], dtype=float)

    demand = np.array([
        10, 8, 7, 5
    ], dtype=float)

    actual_demand = np.array([
        9, 10, 6, 5
    ], dtype=float)

    candidates = np.arange(4)

    threshold = 10

    fleet_size = 2

    print("\nTesting OR-Tools optimization...")

    result = optimize_allocation(
        candidates,
        travel_times,
        demand,
        fleet_size,
        threshold
    )

    metrics = evaluate_allocation(
        result["selected_indices"],
        travel_times,
        demand,
        actual_demand,
        threshold
    )

    assert result["solver_status"] == "OPTIMAL"

    assert np.isclose(
        metrics["predicted_coverage_percentage"],
        100
    )

    print(f"Solver status: {result['solver_status']}")

    print(
        f"Selected locations: "
        f"{result['selected_indices'].tolist()}"
    )

    print(
        f"Demand coverage: "
        f"{metrics['predicted_coverage_percentage']:.2f}%"
    )

    print("\nTesting greedy allocation...")

    greedy_selected = greedy_allocation(
        candidates,
        travel_times,
        demand,
        fleet_size,
        threshold
    )

    greedy_metrics = evaluate_allocation(
        greedy_selected,
        travel_times,
        demand,
        actual_demand,
        threshold
    )

    assert np.isclose(
        greedy_metrics["predicted_coverage_percentage"],
        100
    )

    print("Greedy allocation: PASSED")

    print("\nTesting demand ranking...")

    ranked = demand_ranking_allocation(
        candidates,
        demand,
        fleet_size
    )

    ranked_metrics = evaluate_allocation(
        ranked,
        travel_times,
        demand,
        actual_demand,
        threshold
    )

    assert np.isclose(
        ranked_metrics["predicted_coverage_percentage"],
        60
    )

    print("Demand ranking: PASSED")

    print("\nTesting random allocation...")

    rng = np.random.default_rng(42)

    random_selected = random_allocation(
        candidates,
        fleet_size,
        rng
    )

    assert len(random_selected) == fleet_size

    assert len(np.unique(random_selected)) == fleet_size

    print("Random allocation: PASSED")

    print("\nTesting invalid fleet size...")

    try:

        optimize_allocation(
            candidates,
            travel_times,
            demand,
            5,
            threshold
        )

    except ValueError:

        print("Invalid fleet size validation: PASSED")

    else:

        raise AssertionError(
            "Invalid fleet size was accepted."
        )

    print("\n========== ALL SELF-TESTS PASSED ==========")


if __name__ == "__main__":
    run_self_test()
