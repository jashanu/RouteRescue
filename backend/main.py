from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from database.app_connection import app_engine
from backend.routers import (
    demand,
    geography,
    forecasts,
    optimization
)

app = FastAPI(
    title="RouteRescue API",
    description=(
        "Emergency demand forecasting and "
        "ambulance allocation simulation platform."
    ),
    version="1.0.0"
)
app.include_router(demand.router)
app.include_router(geography.router)
app.include_router(forecasts.router)
app.include_router(optimization.router)

@app.get("/")
def root():
    return {
        "application": "RouteRescue",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/api/health")
def health_check():
    try:
        with app_engine.connect() as connection:

            database = connection.execute(
                text("SELECT current_database();")
            ).scalar()

            user = connection.execute(
                text("SELECT current_user;")
            ).scalar()

            districts = connection.execute(
                text("SELECT COUNT(*) FROM districts;")
            ).scalar()

        return {
            "status": "healthy",
            "database": database,
            "database_user": user,
            "districts": districts
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection unavailable"
        )