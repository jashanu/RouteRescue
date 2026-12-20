
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def combine_historical_data():
    project_root = Path(__file__).resolve().parents[2]

    input_dir = project_root / "data" / "raw" / "historical"
    output_dir = project_root / "data" / "processed"

    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "fdny_ems_2016_2018.parquet"

    years = [2016, 2017, 2018]

    reference_schema = pq.ParquetFile(
        input_dir / "fdny_ems_2016.parquet"
    ).schema_arrow

    total_records = 0

    print("\n========== COMBINING HISTORICAL DATA ==========")

    with pq.ParquetWriter(
        output_file,
        reference_schema
    ) as writer:

        for year in years:
            input_file = input_dir / f"fdny_ems_{year}.parquet"

            print(f"\nProcessing {year}...")

            parquet_file = pq.ParquetFile(input_file)
            year_records = 0

            for batch in parquet_file.iter_batches(batch_size=50000):

                # Reorder columns to match the reference schema.
                table = pa.Table.from_batches([batch])

                table = table.select(reference_schema.names)

                writer.write_table(table)

                year_records += table.num_rows

            total_records += year_records

            print(f"Records added: {year_records:,}")

    file_size = output_file.stat().st_size / (1024 ** 2)

    print("\n========== COMBINATION COMPLETE ==========")
    print(f"Total records: {total_records:,}")
    print(f"Output file: {output_file}")
    print(f"File size: {file_size:.2f} MB")


if __name__ == "__main__":
    combine_historical_data()
