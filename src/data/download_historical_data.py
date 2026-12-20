
from pathlib import Path

import pandas as pd
import requests


BASE_URL = "https://data.cityofnewyork.us/resource/76xm-jjuj.json"

START_YEAR = 2016
END_YEAR = 2018

BATCH_SIZE = 50000


def download_year(year):
    project_root = Path(__file__).resolve().parents[2]

    output_dir = project_root / "data" / "raw" / "historical"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"fdny_ems_{year}.parquet"

    if output_path.exists():
        print(f"{year}: Already downloaded. Skipping.")
        return

    print(f"\nDownloading {year}...")

    all_batches = []
    offset = 0

    while True:
        params = {
            "$where": (
                f"incident_datetime >= '{year}-01-01T00:00:00' "
                f"AND incident_datetime < '{year + 1}-01-01T00:00:00'"
            ),
            "$limit": BATCH_SIZE,
            "$offset": offset,
            "$order": "incident_datetime ASC"
        }

        response = requests.get(
            BASE_URL,
            params=params,
            timeout=120
        )

        response.raise_for_status()

        records = response.json()

        if not records:
            break

        batch = pd.DataFrame(records)
        all_batches.append(batch)

        offset += len(records)

        print(f"Downloaded {offset:,} records...")

        if len(records) < BATCH_SIZE:
            break

    if not all_batches:
        print(f"No records found for {year}.")
        return

    df = pd.concat(all_batches, ignore_index=True)

    df.to_parquet(output_path, index=False)

    print(f"\n{year} complete!")
    print(f"Total records: {len(df):,}")
    print(f"Saved to: {output_path}")


if __name__ == "__main__":
    for year in range(START_YEAR, END_YEAR + 1):
        download_year(year)
