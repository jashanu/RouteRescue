
from pathlib import Path

import pyarrow.parquet as pq


def inspect_schema_differences():
    project_root = Path(__file__).resolve().parents[2]
    data_dir = project_root / "data" / "raw" / "historical"

    years = [2016, 2017, 2018]
    schemas = {}

    for year in years:
        file_path = data_dir / f"fdny_ems_{year}.parquet"
        parquet_file = pq.ParquetFile(file_path)
        schemas[year] = parquet_file.schema_arrow

    reference = schemas[2016]

    print("\n========== COLUMN NAME DIFFERENCES ==========")

    reference_names = set(reference.names)

    for year, schema in schemas.items():
        current_names = set(schema.names)

        print(f"\n{year}")
        print("Missing columns:", sorted(reference_names - current_names))
        print("Extra columns:", sorted(current_names - reference_names))

    print("\n========== DATA TYPE DIFFERENCES ==========")

    for year, schema in schemas.items():
        print(f"\n{year}")

        for column in reference.names:
            if column not in schema.names:
                continue

            reference_type = reference.field(column).type
            current_type = schema.field(column).type

            if reference_type != current_type:
                print(
                    f"{column}: "
                    f"2016={reference_type}, "
                    f"{year}={current_type}"
                )


if __name__ == "__main__":
    inspect_schema_differences()
