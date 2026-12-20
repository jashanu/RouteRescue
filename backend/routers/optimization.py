import time
from datetime import datetime
from pathlib import Path
from typing import Literal

import numpy as np

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database.app_connection import app_engine

from src.optimization.allocation_engine import (
    optimize_allocation,
    greedy_allocation,
    evaluate_allocation,
    demand_ranking_allocation,
    random_allocation
)


router = APIRouter(
    prefix="/api/optimization",
    tags=["Ambulance Optimization"]
)

ROOT_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT_DIR / "data" / "processed"


class OptimizationRequest(BaseModel):

    timestamp: datetime

    fleet_size: int = Field(
        default=10,
        ge=1,
        le=59
    )

    threshold_minutes: float = Field(
        default=15,
        ge=3,
        le=60
    )

    demand_source: Literal[
        "xgboost",
        "historical"
    ] = "xgboost"

    algorithm: Literal[
        "ortools",
        "greedy"
    ] = "ortools"


def load_scenario(timestamp):

    query = """
        SELECT
            d.district_id,
            d.district_borough,
            d.region_type,
            d.latitude,
            d.longitude,
            f.predicted_district_demand,
            f.actual_district_demand,
            f.historical_average
        FROM district_forecasts f
        JOIN districts d
            ON f.district_id = d.district_id
        WHERE f.datetime = :timestamp
        ORDER BY d.district_id;
    """

    try:

        with app_engine.connect() as connection:

            result = connection.execute(
                text(query),
                {"timestamp": timestamp}
            )

            rows = [
                dict(row)
                for row in result.mappings()
            ]

    except SQLAlchemyError:

        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve scenario data"
        )

    if not rows:

        raise HTTPException(
            status_code=404,
            detail="No forecasts available for this hour"
        )

    return rows


def load_travel_times(rows):

    try:

        travel_times = np.load(
            DATA_DIR / "district_travel_time_matrix.npy"
        )

        district_ids = np.load(
            DATA_DIR / "district_distance_ids.npy"
        )

    except (OSError, ValueError):

        raise HTTPException(
            status_code=500,
            detail="Unable to load travel-time matrix"
        )

    scenario_ids = np.array([
        row["district_id"]
        for row in rows
    ])

    if not np.array_equal(
        district_ids,
        scenario_ids
    ):

        raise HTTPException(
            status_code=500,
            detail="District IDs do not match travel-time matrix"
        )

    return travel_times


@router.post("/run")
def run_optimization(request: OptimizationRequest):

    start = time.perf_counter()

    timestamp = request.timestamp

    if (
        timestamp.tzinfo is not None
        or timestamp.minute != 0
        or timestamp.second != 0
        or timestamp.microsecond != 0
    ):

        raise HTTPException(
            status_code=422,
            detail="Provide a local timestamp on an exact hour"
        )

    rows = load_scenario(timestamp)

    travel_times = load_travel_times(rows)

    candidate_indices = np.array([
        i
        for i, row in enumerate(rows)
        if row["region_type"] == "Community District"
    ], dtype=int)

    demand_column = (
        "predicted_district_demand"
        if request.demand_source == "xgboost"
        else "historical_average"
    )

    demand = np.array([
        row[demand_column]
        for row in rows
    ], dtype=float)

    actual_demand = np.array([
        row["actual_district_demand"]
        for row in rows
    ], dtype=float)

    solver_status = None
    optimality_gap = None

    try:

        if request.algorithm == "ortools":

            result = optimize_allocation(
                candidate_indices,
                travel_times,
                demand,
                request.fleet_size,
                request.threshold_minutes,
                time_limit=10,
                workers=4
            )

            selected_indices = result[
                "selected_indices"
            ]

            solver_status = result[
                "solver_status"
            ]

            optimality_gap = result[
                "optimality_gap_percentage"
            ]

        else:

            selected_indices = greedy_allocation(
                candidate_indices,
                travel_times,
                demand,
                request.fleet_size,
                request.threshold_minutes
            )

            solver_status = "HEURISTIC"

        metrics = evaluate_allocation(
            selected_indices,
            travel_times,
            demand,
            actual_demand,
            request.threshold_minutes
        )

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except RuntimeError as error:

        raise HTTPException(
            status_code=503,
            detail=str(error)
        )

    if not np.isfinite(
        metrics["actual_coverage_percentage"]
    ):

        metrics["actual_coverage_percentage"] = None

    selected_locations = []

    for index in selected_indices:

        row = rows[int(index)]

        selected_locations.append({
            "district_id": row["district_id"],
            "borough": row["district_borough"],
            "latitude": row["latitude"],
            "longitude": row["longitude"],
            "ambulances": 1,
            "local_demand": float(demand[index])
        })

    nearest_positions = np.argmin(
        travel_times[selected_indices, :],
        axis=0
    )

    nearest_times = travel_times[
        selected_indices, :
    ].min(axis=0)

    selected_set = set(
        selected_indices.tolist()
    )

    region_coverage = []

    for i, row in enumerate(rows):

        nearest_index = int(
            selected_indices[nearest_positions[i]]
        )

        covered = bool(
            nearest_times[i]
            <= request.threshold_minutes
        )

        region_coverage.append({
            "district_id": row["district_id"],
            "borough": row["district_borough"],
            "region_type": row["region_type"],
            "latitude": row["latitude"],
            "longitude": row["longitude"],
            "estimated_demand": float(demand[i]),
            "actual_demand": float(actual_demand[i]),
            "covered": covered,
            "selected_location": i in selected_set,
            "nearest_ambulance_district": (
                rows[nearest_index]["district_id"]
            ),
            "estimated_travel_minutes": float(
                nearest_times[i]
            )
        })

    return {
        "timestamp": timestamp,
        "algorithm": request.algorithm,
        "demand_source": request.demand_source,
        "fleet_size": request.fleet_size,
        "threshold_minutes": request.threshold_minutes,
        "solver_status": solver_status,
        "optimality_gap_percentage": optimality_gap,
        "execution_time_seconds": (
            time.perf_counter() - start
        ),
        "total_regions": len(rows),
        "candidate_locations": len(candidate_indices),
        "metrics": metrics,
        "selected_locations": selected_locations,
        "region_coverage": region_coverage,
        "intended_use": (
            "Historical emergency response planning "
            "simulation only"
        )
    }
@router.post("/compare")
def compare_strategies(request: OptimizationRequest):

    start = time.perf_counter()

    timestamp = request.timestamp

    if (
        timestamp.tzinfo is not None
        or timestamp.minute != 0
        or timestamp.second != 0
        or timestamp.microsecond != 0
    ):
        raise HTTPException(
            status_code=422,
            detail="Provide a local timestamp on an exact hour"
        )

    rows = load_scenario(timestamp)
    travel_times = load_travel_times(rows)

    candidates = np.array([
        i for i, row in enumerate(rows)
        if row["region_type"] == "Community District"
    ], dtype=int)

    demand_column = (
        "predicted_district_demand"
        if request.demand_source == "xgboost"
        else "historical_average"
    )

    demand = np.array([
        row[demand_column] for row in rows
    ], dtype=float)

    actual = np.array([
        row["actual_district_demand"]
        for row in rows
    ], dtype=float)

    fleet = request.fleet_size
    threshold = request.threshold_minutes

    results = []

    def calculate_metrics(
        name,
        selected,
        execution_time,
        status,
        gap=None
    ):

        metrics = evaluate_allocation(
            selected,
            travel_times,
            demand,
            actual,
            threshold
        )

        if not np.isfinite(
            metrics["actual_coverage_percentage"]
        ):
            metrics["actual_coverage_percentage"] = None

        return {
            "strategy": name,
            "solver_status": status,
            "optimality_gap_percentage": gap,
            "execution_time_seconds": execution_time,
            "selected_districts": [
                rows[int(i)]["district_id"]
                for i in selected
            ],
            **metrics
        }

    try:

        # 1. OR-Tools optimization

        optimized = optimize_allocation(
            candidates,
            travel_times,
            demand,
            fleet,
            threshold,
            time_limit=10,
            workers=4
        )

        results.append(calculate_metrics(
            "OR-Tools",
            optimized["selected_indices"],
            optimized["execution_time_seconds"],
            optimized["solver_status"],
            optimized["optimality_gap_percentage"]
        ))

        # 2. Greedy optimization

        strategy_start = time.perf_counter()

        greedy = greedy_allocation(
            candidates,
            travel_times,
            demand,
            fleet,
            threshold
        )

        results.append(calculate_metrics(
            "Greedy",
            greedy,
            time.perf_counter() - strategy_start,
            "HEURISTIC"
        ))

        # 3. Demand ranking

        strategy_start = time.perf_counter()

        ranked = demand_ranking_allocation(
            candidates,
            demand,
            fleet
        )

        results.append(calculate_metrics(
            "Demand Ranking",
            ranked,
            time.perf_counter() - strategy_start,
            "BASELINE"
        ))

        # 4. Random allocation baseline

        rng = np.random.default_rng(42)

        random_trials = []

        number_of_trials = 100

        strategy_start = time.perf_counter()

        for _ in range(number_of_trials):

            selected = random_allocation(
                candidates,
                fleet,
                rng
            )

            metrics = evaluate_allocation(
                selected,
                travel_times,
                demand,
                actual,
                threshold
            )

            random_trials.append(metrics)

        random_metrics = {}

        for key in random_trials[0]:

            values = np.array([
                trial[key]
                for trial in random_trials
            ], dtype=float)

            valid_values = values[np.isfinite(values)]

            random_metrics[key] = (
                float(valid_values.mean())
                if len(valid_values) > 0
                else None
            )

        results.append({
            "strategy": "Random Allocation",
            "solver_status": "BASELINE",
            "optimality_gap_percentage": None,
            "number_of_trials": number_of_trials,
            "execution_time_seconds": (
                time.perf_counter() - strategy_start
            ) / number_of_trials,
            "selected_districts": None,
            **random_metrics
        })

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except RuntimeError as error:

        raise HTTPException(
            status_code=503,
            detail=str(error)
        )

    results.sort(
        key=lambda item: item[
            "predicted_coverage_percentage"
        ],
        reverse=True
    )

    best_strategy = results[0]

    random_baseline = next(
        item for item in results
        if item["strategy"] == "Random Allocation"
    )

    improvement = (
        best_strategy["predicted_coverage_percentage"]
        - random_baseline["predicted_coverage_percentage"]
    )

    return {
        "timestamp": timestamp,
        "fleet_size": fleet,
        "threshold_minutes": threshold,
        "demand_source": request.demand_source,
        "best_strategy": best_strategy["strategy"],
        "improvement_over_random_pp": improvement,
        "total_execution_time_seconds": (
            time.perf_counter() - start
        ),
        "strategies": results,
        "intended_use": (
            "Historical emergency response planning "
            "simulation only"
        )
    }