from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database.app_connection import app_engine

router = APIRouter(
    prefix="/api/demand",
    tags=["Historical Demand"]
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
            detail="Unable to retrieve demand data"
        )


@router.get("/summary")
def demand_summary():

    query = """
        SELECT
            COUNT(*) AS total_incidents,
            MIN(incident_datetime) AS earliest_incident,
            MAX(incident_datetime) AS latest_incident,
            COUNT(DISTINCT borough) AS borough_categories,
            COUNT(DISTINCT district_id) AS districts
        FROM ems_incidents;
    """

    return execute_query(query)[0]


@router.get("/boroughs")
def demand_by_borough():

    query = """
        SELECT
            borough,
            COUNT(*) AS total_incidents
        FROM ems_incidents
        GROUP BY borough
        ORDER BY total_incidents DESC;
    """

    return execute_query(query)


@router.get("/hourly")
def demand_by_hour():

    query = """
        SELECT
            EXTRACT(HOUR FROM datetime)::INTEGER AS hour,
            SUM(incident_count) AS total_incidents
        FROM hourly_demand
        GROUP BY hour
        ORDER BY hour;
    """

    return execute_query(query)


@router.get("/yearly")
def demand_by_year():

    query = """
        SELECT
            EXTRACT(YEAR FROM datetime)::INTEGER AS year,
            SUM(incident_count) AS total_incidents
        FROM hourly_demand
        GROUP BY year
        ORDER BY year;
    """

    return execute_query(query)


@router.get("/weekday")
def demand_by_weekday():

    query = """
        SELECT
            EXTRACT(ISODOW FROM datetime)::INTEGER AS weekday,
            SUM(incident_count) AS total_incidents
        FROM hourly_demand
        GROUP BY weekday
        ORDER BY weekday;
    """

    return execute_query(query)


@router.get("/monthly")
def demand_by_month():

    query = """
        SELECT
            EXTRACT(MONTH FROM datetime)::INTEGER AS month,
            SUM(incident_count) AS total_incidents
        FROM hourly_demand
        GROUP BY month
        ORDER BY month;
    """

    return execute_query(query)