from pathlib import Path
import time

import pandas as pd
import pyarrow.parquet as pq

from database.connection import engine

ROOT_DIR = Path(__file__).resolve().parents[1]

FILE_PATH = (
    ROOT_DIR / "data" / "processed"
    / "fdny_ems_2016_2018.parquet"
)

EXPECTED_ROWS = 4_435_579
BATCH_SIZE = 50000

COLUMN_MAPPING = {
    "incident_id": "incident_id",
    "incident_datetime": "incident_datetime",
    "borough": "borough",
    "communitydistrict": "district_id",
    "initial_call_type": "initial_call_type",
    "final_call_type": "final_call_type",
    "initial_severity_level_code": "initial_severity_level",
    "final_severity_level_code": "final_severity_level",
    "dispatch_response_seconds_qy": "dispatch_response_seconds",
    "incident_response_seconds_qy": "incident_response_seconds",
    "incident_travel_tm_seconds_qy": "incident_travel_seconds"
}

INTEGER_COLUMNS = [
    "incident_id",
    "district_id",
    "initial_severity_level",
    "final_severity_level",
    "dispatch_response_seconds",
    "incident_response_seconds",
    "incident_travel_seconds"
]

parquet_file = pq.ParquetFile(FILE_PATH)

assert parquet_file.metadata.num_rows == EXPECTED_ROWS

start_time = time.time()
total_imported = 0

print("\n========== EMS INCIDENT IMPORT ==========")
print(f"Expected records: {EXPECTED_ROWS:,}")

connection = engine.raw_connection()

try:
    with connection.cursor() as cursor:

        cursor.execute("SELECT district_id FROM districts;")
        valid_districts = {row[0] for row in cursor.fetchall()}

        # Replace previously imported records
        cursor.execute("TRUNCATE TABLE ems_incidents;")

        copy_query = """
            COPY ems_incidents (
                incident_id,
                incident_datetime,
                borough,
                district_id,
                initial_call_type,
                final_call_type,
                initial_severity_level,
                final_severity_level,
                dispatch_response_seconds,
                incident_response_seconds,
                incident_travel_seconds
            )
            FROM STDIN
        """

        with cursor.copy(copy_query) as copy:

            for batch in parquet_file.iter_batches(
                batch_size=BATCH_SIZE,
                columns=list(COLUMN_MAPPING.keys())
            ):

                df = batch.to_pandas()
                df = df.rename(columns=COLUMN_MAPPING)

                df["incident_datetime"] = pd.to_datetime(
                    df["incident_datetime"],
                    errors="raise"
                )

                for column in INTEGER_COLUMNS:
                    df[column] = pd.to_numeric(
                        df[column],
                        errors="raise"
                    ).astype("Int64")

                # Preserve missing or invalid district IDs as NULL
                df["district_id"] = df["district_id"].where(
                    df["district_id"].isin(valid_districts)
                )

                df = df[list(COLUMN_MAPPING.values())]

                assert df["incident_id"].notna().all()
                assert df["incident_datetime"].notna().all()
                assert df["borough"].notna().all()

                # Convert missing values to SQL NULL
                df = df.astype(object).where(
                    pd.notna(df), None
                )

                for row in df.itertuples(
                    index=False,
                    name=None
                ):
                    copy.write_row(row)

                total_imported += len(df)

                percentage = (
                    total_imported / EXPECTED_ROWS * 100
                )

                print(
                    f"Imported {total_imported:,} / "
                    f"{EXPECTED_ROWS:,} "
                    f"({percentage:.2f}%)"
                )

        cursor.execute("SELECT COUNT(*) FROM ems_incidents;")
        database_count = cursor.fetchone()[0]

        assert total_imported == EXPECTED_ROWS
        assert database_count == EXPECTED_ROWS

    connection.commit()

except Exception:
    connection.rollback()
    raise

finally:
    connection.close()

elapsed = time.time() - start_time

print("\n========== IMPORT COMPLETE ==========")
print(f"Total imported: {total_imported:,}")
print(f"Database records: {database_count:,}")
print(f"Time taken: {elapsed / 60:.2f} minutes")
print("All validation checks passed.")