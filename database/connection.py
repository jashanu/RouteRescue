import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# Load database credentials
ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

# Construct the database connection URL
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME"),
)

# Create a reusable database engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)


def test_connection():
    with engine.connect() as connection:
        database = connection.execute(
            text("SELECT current_database();")
        ).scalar()

        version = connection.execute(
            text("SELECT PostGIS_Version();")
        ).scalar()

        print("\n========== DATABASE CONNECTION ==========")
        print("Connection successful!")
        print(f"Database: {database}")
        print(f"PostGIS version: {version}")


if __name__ == "__main__":
    test_connection()