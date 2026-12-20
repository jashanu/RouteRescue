
import requests


def check_data_coverage():
    url = "https://data.cityofnewyork.us/resource/76xm-jjuj.json"

    params = {
        "$select": "date_extract_y(incident_datetime) AS year, count(*) AS records",
        "$group": "year",
        "$order": "year"
    }

    print("Checking historical data coverage...")

    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status()

    results = response.json()

    print("\n========== RECORDS AVAILABLE BY YEAR ==========")

    total = 0

    for row in results:
        year = row["year"]
        count = int(row["records"])

        print(f"{year}: {count:,} records")
        total += count

    print("\n========== SUMMARY ==========")
    print(f"Total records across years: {total:,}")


if __name__ == "__main__":
    check_data_coverage()
