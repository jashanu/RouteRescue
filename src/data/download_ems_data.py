
from pathlib import Path

import pandas as pd
import requests


def download_ems_data():
    # Find the project's root directory
    project_root = Path(__file__).resolve().parents[2]

    # Destination for the downloaded dataset
    output_path = project_root / "data" / "raw" / "fdny_ems_sample.csv"

    # Official NYC Open Data API
    url = "https://data.cityofnewyork.us/resource/76xm-jjuj.json"

    # Download the 10,000 most recent records
    params = {
        "$limit": 10000,
        "$order": "incident_datetime DESC"
    }

    print("Downloading FDNY EMS data...")

    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status()

    records = response.json()

    if not records:
        print("No records were returned.")
        return

    # Convert the downloaded records into a DataFrame
    df = pd.DataFrame(records)

    # Save the data as a CSV file
    df.to_csv(output_path, index=False)

    print("\nDownload successful!")
    print(f"Records downloaded: {len(df)}")
    print(f"Columns: {len(df.columns)}")
    print(f"Saved to: {output_path}")


if __name__ == "__main__":
    download_ems_data()
