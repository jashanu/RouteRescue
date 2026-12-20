import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)

TIMESTAMP = "2018-07-02T14:00:00"

SCENARIO = {
    "timestamp": TIMESTAMP,
    "fleet_size": 10,
    "threshold_minutes": 15,
    "demand_source": "xgboost",
    "algorithm": "ortools"
}


# ==============================
# SYSTEM TESTS
# ==============================

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["application"] == "RouteRescue"


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["database"] == "route_rescue"
    assert data["database_user"] == "route_rescue_app"
    assert data["districts"] == 71


# ==============================
# HISTORICAL DEMAND TESTS
# ==============================

def test_demand_summary():
    response = client.get("/api/demand/summary")
    assert response.status_code == 200
    assert response.json()["total_incidents"] == 4435579


def test_borough_demand():
    response = client.get("/api/demand/boroughs")
    assert response.status_code == 200

    data = response.json()

    assert len(data) == 6
    assert sum(
        row["total_incidents"] for row in data
    ) == 4435579


@pytest.mark.parametrize(
    "endpoint, expected_rows",
    [
        ("hourly", 24),
        ("yearly", 3),
        ("weekday", 7),
        ("monthly", 12)
    ]
)
def test_demand_patterns(endpoint, expected_rows):
    response = client.get(f"/api/demand/{endpoint}")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == expected_rows
    assert sum(
        row["total_incidents"] for row in data
    ) == 4435556


# ==============================
# GEOGRAPHY TESTS
# ==============================

def test_districts():
    response = client.get("/api/geography/districts")

    assert response.status_code == 200
    assert len(response.json()) == 71


def test_geojson():
    response = client.get(
        "/api/geography/districts/geojson"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 71

    for feature in data["features"]:
        assert feature["type"] == "Feature"
        assert feature["geometry"] is not None


def test_candidate_locations():
    response = client.get("/api/geography/locations")

    assert response.status_code == 200
    assert len(response.json()) == 59

    for location in response.json():
        assert location["region_type"] == "Community District"


# ==============================
# FORECAST TESTS
# ==============================

def test_forecast_range():
    response = client.get("/api/forecasts/range")

    assert response.status_code == 200

    data = response.json()

    assert data["available_hours"] == 4247
    assert data["total_forecasts"] == 301537


def test_available_hours():
    response = client.get(
        "/api/forecasts/available-hours"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_hours"] == 4247
    assert len(data["available_hours"]) == 4247
    assert TIMESTAMP in data["available_hours"]


def test_district_forecasts():
    response = client.get(
        "/api/forecasts/districts",
        params={"timestamp": TIMESTAMP}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_districts"] == 71
    assert len(data["districts"]) == 71

    for district in data["districts"]:
        assert district["predicted_district_demand"] >= 0


def test_borough_forecasts():
    response = client.get(
        "/api/forecasts/boroughs",
        params={"timestamp": TIMESTAMP}
    )

    assert response.status_code == 200
    assert len(response.json()["boroughs"]) == 5


def test_forecast_summary():
    response = client.get(
        "/api/forecasts/summary",
        params={"timestamp": TIMESTAMP}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_districts"] == 71
    assert data["total_actual_demand"] == 252

    assert data["total_predicted_demand"] == pytest.approx(
        260.42,
        abs=0.02
    )


def test_unavailable_forecast():
    response = client.get(
        "/api/forecasts/summary",
        params={"timestamp": "2026-01-01T12:00:00"}
    )

    assert response.status_code == 404


def test_invalid_forecast_timestamp():
    response = client.get(
        "/api/forecasts/summary",
        params={"timestamp": "invalid"}
    )

    assert response.status_code == 422


def test_non_hourly_timestamp():
    response = client.get(
        "/api/forecasts/summary",
        params={"timestamp": "2018-07-02T14:30:00"}
    )

    assert response.status_code == 422


# ==============================
# OPTIMIZATION TESTS
# ==============================

@pytest.mark.parametrize(
    "algorithm",
    ["ortools", "greedy"]
)
def test_optimization(algorithm):

    request = {
        **SCENARIO,
        "algorithm": algorithm
    }

    response = client.post(
        "/api/optimization/run",
        json=request
    )

    assert response.status_code == 200

    data = response.json()

    assert data["fleet_size"] == 10
    assert data["total_regions"] == 71
    assert data["candidate_locations"] == 59

    assert len(data["selected_locations"]) == 10
    assert len(data["region_coverage"]) == 71

    selected_ids = [
        row["district_id"]
        for row in data["selected_locations"]
    ]

    assert len(set(selected_ids)) == 10

    coverage = data["metrics"][
        "predicted_coverage_percentage"
    ]

    assert 0 <= coverage <= 100

    for region in data["region_coverage"]:
        assert region["covered"] == (
            region["estimated_travel_minutes"]
            <= request["threshold_minutes"]
        )


def test_historical_optimization():

    request = {
        **SCENARIO,
        "demand_source": "historical",
        "algorithm": "greedy"
    }

    response = client.post(
        "/api/optimization/run",
        json=request
    )

    assert response.status_code == 200
    assert response.json()["demand_source"] == "historical"


def test_strategy_comparison():
    response = client.post(
        "/api/optimization/compare",
        json=SCENARIO
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["strategies"]) == 4

    names = {
        strategy["strategy"]
        for strategy in data["strategies"]
    }

    assert names == {
        "OR-Tools",
        "Greedy",
        "Demand Ranking",
        "Random Allocation"
    }

    coverage = [
        strategy["predicted_coverage_percentage"]
        for strategy in data["strategies"]
    ]

    assert all(0 <= value <= 100 for value in coverage)
    assert coverage == sorted(coverage, reverse=True)

    assert data["best_strategy"] == (
        data["strategies"][0]["strategy"]
    )


@pytest.mark.parametrize(
    "field, invalid_value",
    [
        ("fleet_size", 0),
        ("fleet_size", 60),
        ("threshold_minutes", -5),
        ("threshold_minutes", 100),
        ("algorithm", "invalid"),
        ("demand_source", "invalid"),
        ("timestamp", "invalid")
    ]
)
def test_invalid_optimization_requests(
    field,
    invalid_value
):

    request = {
        **SCENARIO,
        field: invalid_value
    }

    response = client.post(
        "/api/optimization/run",
        json=request
    )

    assert response.status_code == 422


def test_unavailable_optimization():

    request = {
        **SCENARIO,
        "timestamp": "2026-01-01T12:00:00"
    }

    response = client.post(
        "/api/optimization/run",
        json=request
    )

    assert response.status_code == 404