import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

APP_DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("APP_DB_USER"),
    password=os.getenv("APP_DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME"),
)

app_engine = create_engine(
    APP_DATABASE_URL,
    pool_pre_ping=True
)


def test_connection():
    with app_engine.connect() as connection:

        user = connection.execute(
            text("SELECT current_user;")
        ).scalar()

        count = connection.execute(
            text("SELECT COUNT(*) FROM districts;")
        ).scalar()

        assert user == "route_rescue_app"
        assert count == 71

        print("\n========== APPLICATION CONNECTION ==========")
        print("Connection successful!")
        print(f"Connected as: {user}")
        print(f"Districts accessible: {count}")
        print("All validation checks passed.")


if __name__ == "__main__":
    test_connection()