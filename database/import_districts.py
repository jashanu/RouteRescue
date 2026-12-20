from pathlib import Path

import geopandas as gpd
import pandas as pd
from sqlalchemy import text

from database.connection import engine

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data" / "processed"

# Load district boundaries and representative locations
districts = gpd.read_file(
    DATA_DIR / "community_district_demand.geojson"
)

locations = pd.read_csv(
    DATA_DIR / "district_locations.csv"
)

districts = districts.to_crs(epsg=4326)

districts["district_id"] = districts["district_id"].astype(int)
locations["district_id"] = locations["district_id"].astype(int)

# Combine boundaries with representative locations
districts = districts[["district_id", "geometry"]].merge(
    locations,
    on="district_id",
    validate="one_to_one"
)

assert len(districts) == 71
assert districts["district_id"].is_unique
assert districts.geometry.is_valid.all()

# Prepare database insertion query
query = text("""
    INSERT INTO districts (
        district_id,
        district_borough,
        region_type,
        latitude,
        longitude,
        area_sq_km,
        boundary,
        representative_point
    )
    VALUES (
        :district_id,
        :district_borough,
        :region_type,
        :latitude,
        :longitude,
        :area_sq_km,
        ST_Multi(ST_GeomFromText(:boundary, 4326)),
        ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)
    )
    ON CONFLICT (district_id) DO UPDATE SET
        district_borough = EXCLUDED.district_borough,
        region_type = EXCLUDED.region_type,
        latitude = EXCLUDED.latitude,
        longitude = EXCLUDED.longitude,
        area_sq_km = EXCLUDED.area_sq_km,
        boundary = EXCLUDED.boundary,
        representative_point = EXCLUDED.representative_point;
""")

records = []

for _, row in districts.iterrows():
    records.append({
        "district_id": int(row["district_id"]),
        "district_borough": row["district_borough"],
        "region_type": row["region_type"],
        "latitude": float(row["latitude"]),
        "longitude": float(row["longitude"]),
        "area_sq_km": float(row["area_sq_km"]),
        "boundary": row.geometry.wkt
    })

# Import records and validate
with engine.begin() as connection:
    connection.execute(query, records)

    total = connection.execute(
        text("SELECT COUNT(*) FROM districts;")
    ).scalar()

    valid_boundaries = connection.execute(
        text("""
            SELECT COUNT(*)
            FROM districts
            WHERE ST_IsValid(boundary);
        """)
    ).scalar()

    points_inside = connection.execute(
        text("""
            SELECT COUNT(*)
            FROM districts
            WHERE ST_Covers(boundary, representative_point);
        """)
    ).scalar()

    assert total == 71
    assert valid_boundaries == 71
    assert points_inside == 71

print("\n========== DISTRICT IMPORT ==========")
print("Import successful!")
print(f"Total districts: {total}")
print(f"Valid boundaries: {valid_boundaries}")
print(f"Representative points inside boundaries: {points_inside}")
print("All validation checks passed.")