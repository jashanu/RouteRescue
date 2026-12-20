
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq


def analyze_missing_values():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "fdny_ems_2016_2018.parquet"
    )

    output_dir = project_root / "data" / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)

    parquet_file = pq.ParquetFile(input_file)

    missing_counts = {
        column: 0
        for column in parquet_file.schema_arrow.names
    }

    total_records = parquet_file.metadata.num_rows

    print("\n========== MISSING VALUE ANALYSIS ==========")

    for batch in parquet_file.iter_batches(batch_size=50000):
        table = batch.to_pandas()

        for column in table.columns:
            missing_counts[column] += table[column].isna().sum()

    results = pd.DataFrame({
        "column": list(missing_counts.keys()),
        "missing_count": list(missing_counts.values())
    })

    results["missing_percentage"] = (
        results["missing_count"] / total_records * 100
    )

    results = results.sort_values(
        by="missing_percentage",
        ascending=False
    )

    print(f"\nTotal records: {total_records:,}")

    print("\n========== MISSING VALUES BY COLUMN ==========")

    print(results.to_string(
        index=False,
        formatters={
            "missing_percentage": "{:.2f}%".format
        }
    ))

    output_file = output_dir / "missing_values_report.csv"

    results.to_csv(output_file, index=False)

    print(f"\nReport saved to: {output_file}")

    print("\n========== ANALYSIS COMPLETE ==========")


if __name__ == "__main__":
    analyze_missing_values()
