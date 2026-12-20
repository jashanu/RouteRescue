
from pathlib import Path
import requests
import geopandas as gpd


def download_boundaries():

    project_root = Path(__file__).resolve().parents[2]

    output_dir = (
        project_root / "data" / "external" / "geospatial"
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    datasets = {
        "borough_boundaries": (
            "https://data.cityofnewyork.us/resource/"
            "gthc-hcne.geojson"
        ),
        "community_district_boundaries": (
            "https://data.cityofnewyork.us/resource/"
            "5crt-au7u.geojson"
        )
    }

    print("\n========== DOWNLOADING GEOGRAPHIC DATA ==========")

    for name, url in datasets.items():

        output_file = output_dir / f"{name}.geojson"

        if output_file.exists():

            print(f"\nAlready downloaded: {name}")

        else:

            print(f"\nDownloading: {name}")

            response = requests.get(
                url,
                params={"$limit": 5000},
                timeout=120
            )

            response.raise_for_status()

            geojson = response.json()

            if not geojson.get("features"):
                raise ValueError(
                    f"No geographic features found for {name}"
                )

            with open(output_file, "wb") as file:
                file.write(response.content)

            print(f"Saved: {output_file}")

        print(f"\n========== INSPECTING {name.upper()} ==========")

        gdf = gpd.read_file(output_file)

        print(f"Geographic records: {len(gdf)}")

        print(f"Coordinate system: {gdf.crs}")

        print(
            f"File size: "
            f"{output_file.stat().st_size / 1024 / 1024:.2f} MB"
        )

        print("\nColumns:")

        for column in gdf.columns:
            print(f"  {column}")

        print("\nGeometry types:")

        print(
            gdf.geometry.geom_type
            .value_counts()
            .to_string()
        )

        print(
            f"\nInvalid geometries: "
            f"{(~gdf.geometry.is_valid).sum()}"
        )

        print(
            f"Missing geometries: "
            f"{gdf.geometry.isna().sum()}"
        )

        print("\nSample attributes:")

        print(
            gdf.drop(columns=["geometry"])
            .head()
            .to_string(index=False)
        )

    print("\n========== DOWNLOAD COMPLETE ==========")


if __name__ == "__main__":
    download_boundaries()
