from datetime import datetime

from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database.app_connection import app_engine

router = APIRouter(
    prefix="/api/forecasts",
    tags=["Demand Forecasting"]
)


def execute_query(query, params=None):
    try:
        with app_engine.connect() as connection:
            result = connection.execute(
                text(query),
                params or {}
            )

            return [
                dict(row)
                for row in result.mappings()
            ]

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve forecast data"
        )


def validate_timestamp(timestamp):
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


@router.get("/available-hours")
def available_hours():

    query = """
        SELECT DISTINCT datetime
        FROM district_forecasts
        ORDER BY datetime;
    """

    rows = execute_query(query)

    return {
        "total_hours": len(rows),
        "available_hours": [
            row["datetime"] for row in rows
        ]
    }


@router.get("/range")
def forecast_range():

    query = """
        SELECT
            MIN(datetime) AS earliest_forecast,
            MAX(datetime) AS latest_forecast,
            COUNT(DISTINCT datetime) AS available_hours,
            COUNT(*) AS total_forecasts
        FROM district_forecasts;
    """

    return execute_query(query)[0]


@router.get("/districts")
def district_forecasts(timestamp: datetime):

    validate_timestamp(timestamp)

    query = """
        SELECT
            f.datetime,
            f.district_id,
            d.district_borough AS borough,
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
        ORDER BY f.district_id;
    """

    rows = execute_query(
        query,
        {"timestamp": timestamp}
    )

    if not rows:
        raise HTTPException(
            status_code=404,
            detail="No forecasts available for this hour"
        )

    return {
        "timestamp": timestamp,
        "total_districts": len(rows),
        "districts": rows
    }


@router.get("/boroughs")
def borough_forecasts(timestamp: datetime):

    validate_timestamp(timestamp)

    query = """
        SELECT
            d.district_borough AS borough,
            SUM(f.predicted_district_demand)
                AS predicted_demand,
            SUM(f.actual_district_demand)
                AS actual_demand,
            SUM(f.historical_average)
                AS historical_average
        FROM district_forecasts f
        JOIN districts d
            ON f.district_id = d.district_id
        WHERE f.datetime = :timestamp
        GROUP BY d.district_borough
        ORDER BY predicted_demand DESC;
    """

    rows = execute_query(
        query,
        {"timestamp": timestamp}
    )

    if not rows:
        raise HTTPException(
            status_code=404,
            detail="No forecasts available for this hour"
        )

    return {
        "timestamp": timestamp,
        "boroughs": rows
    }


@router.get("/summary")
def forecast_summary(timestamp: datetime):

    validate_timestamp(timestamp)

    query = """
        SELECT
            COUNT(*) AS total_districts,
            SUM(predicted_district_demand)
                AS total_predicted_demand,
            SUM(actual_district_demand)
                AS total_actual_demand,
            SUM(historical_average)
                AS total_historical_average,
            AVG(
                ABS(
                    predicted_district_demand
                    - actual_district_demand
                )
            ) AS mean_absolute_error
        FROM district_forecasts
        WHERE datetime = :timestamp;
    """

    result = execute_query(
        query,
        {"timestamp": timestamp}
    )[0]

    if result["total_districts"] == 0:
        raise HTTPException(
            status_code=404,
            detail="No forecasts available for this hour"
        )

    return {
        "timestamp": timestamp,
        **result
    }