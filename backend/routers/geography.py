import json

from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database.app_connection import app_engine

router = APIRouter(
    prefix="/api/geography",
    tags=["Geography"]
)


@router.get("/districts")
def get_districts():

    query = """
        SELECT
            district_id,
            district_borough,
            region_type,
            latitude,
            longitude,
            area_sq_km
        FROM districts
        ORDER BY district_id;
    """

    try:
        with app_engine.connect() as connection:
            result = connection.execute(text(query))

            return [
                dict(row)
                for row in result.mappings()
            ]

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve districts"
        )


@router.get("/districts/geojson")
def get_district_geojson():

    query = """
        SELECT
            district_id,
            district_borough,
            region_type,
            latitude,
            longitude,
            area_sq_km,
            ST_AsGeoJSON(boundary) AS geometry
        FROM districts
        ORDER BY district_id;
    """

    try:
        with app_engine.connect() as connection:
            result = connection.execute(text(query))

            features = []

            for row in result.mappings():

                properties = dict(row)

                geometry = json.loads(
                    properties.pop("geometry")
                )

                features.append({
                    "type": "Feature",
                    "geometry": geometry,
                    "properties": properties
                })

        return {
            "type": "FeatureCollection",
            "features": features
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve geographic boundaries"
        )


@router.get("/locations")
def get_locations():

    query = """
        SELECT
            district_id,
            district_borough,
            region_type,
            latitude,
            longitude
        FROM districts
        WHERE region_type = 'Community District'
        ORDER BY district_id;
    """

    try:
        with app_engine.connect() as connection:
            result = connection.execute(text(query))

            return [
                dict(row)
                for row in result.mappings()
            ]

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve candidate locations"
        )