
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq


def test_date_conversion():
    project_root = Path(__file__).resolve().parents[2]

    file_path = (
        project_root
        / "data"
        / "processed"
        / "fdny_ems_2016_2018.parquet"
    )

    parquet_file = pq.ParquetFile(file_path)

    print("\n========== TIMESTAMP CONVERSION TEST ==========")

    for batch in parquet_file.iter_batches(
        columns=["incident_datetime"],
        batch_size=1000
    ):
        values = batch.column(0).to_pylist()

        dates = pd.to_datetime(
            values,
            format="%Y-%m-%dT%H:%M:%S.%f",
            errors="coerce"
        )

        print("\nOriginal timestamps:")
        print(values[:5])

        print("\nConverted timestamps:")
        print(dates[:5])

        print("\nSuccessfully converted:", dates.notna().sum())
        print("Failed conversions:", dates.isna().sum())

        break


if __name__ == "__main__":
    test_date_conversion()
