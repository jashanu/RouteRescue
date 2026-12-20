
from pathlib import Path
import pandas as pd
import geopandas as gpd
import folium


def build_district_locations():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    input_file = (
        processed_dir / "community_district_demand.geojson"
    )

    output_dir = project_root / "outputs" / "maps"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING GEOGRAPHIC DATA ==========")

    districts = gpd.read_file(input_file)

    districts = districts.to_crs(epsg=4326)

    print(f"Geographic regions: {len(districts)}")

    print("\n========== GENERATING REPRESENTATIVE POINTS ==========")

    projected = districts.to_crs(epsg=32618)

    points = projected.geometry.representative_point()

    points = points.to_crs(epsg=4326)

    districts["latitude"] = points.y
    districts["longitude"] = points.x

    print("\n========== VALIDATING LOCATIONS ==========")

    inside_boundary = districts.geometry.covers(
        points
    )

    print(f"Total locations: {len(points)}")

    print(
        f"Points inside their district: "
        f"{inside_boundary.sum()}"
    )

    print(
        f"Points outside their district: "
        f"{(~inside_boundary).sum()}"
    )

    assert inside_boundary.all()

    assert districts["latitude"].notna().all()
    assert districts["longitude"].notna().all()
    assert districts["district_id"].is_unique

    print("\n========== SAMPLE DISTRICT LOCATIONS ==========")

    location_columns = [
        "district_id",
        "district_borough",
        "region_type",
        "latitude",
        "longitude",
        "total_incidents",
        "average_hourly_demand",
        "area_sq_km"
    ]

    locations = districts[location_columns].copy()

    locations = locations.sort_values("district_id")

    print(
        locations.head(15)
        .round(6)
        .to_string(index=False)
    )

    print("\n========== LOCATION SUMMARY ==========")

    print(
        locations.groupby("district_borough")
        .size()
        .to_string()
    )

    print("\n========== BUILDING LOCATION MAP ==========")

    location_map = folium.Map(
        location=[40.7128, -74.0060],
        zoom_start=10,
        tiles=None,
        control_scale=True
    )

    map_css = """
    <style>
        .leaflet-container {
            background: #e8eff5 !important;
        }
    </style>
    """

    location_map.get_root().header.add_child(
        folium.Element(map_css)
    )

    folium.GeoJson(
        districts.to_json(),
        name="District boundaries",
        style_function=lambda feature: {
            "fillColor": "#cbd5e1",
            "color": "#64748b",
            "weight": 1,
            "fillOpacity": 0.5
        }
    ).add_to(location_map)

    regular_locations = folium.FeatureGroup(
        name="Community district locations"
    )

    joint_locations = folium.FeatureGroup(
        name="Joint Interest Area locations"
    )

    for _, row in locations.iterrows():

        is_joint_area = (
            row["region_type"] == "Joint Interest Area"
        )

        color = (
            "#9333ea" if is_joint_area else "#2563eb"
        )

        target_layer = (
            joint_locations
            if is_joint_area
            else regular_locations
        )

        tooltip = (
            f"District: {row['district_id']}<br>"
            f"Borough: {row['district_borough']}<br>"
            f"Region: {row['region_type']}<br>"
            f"Hourly demand: "
            f"{row['average_hourly_demand']:.2f}<br>"
            f"Latitude: {row['latitude']:.6f}<br>"
            f"Longitude: {row['longitude']:.6f}"
        )

        folium.CircleMarker(
            location=[
                row["latitude"],
                row["longitude"]
            ],
            radius=5,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.9,
            weight=2,
            tooltip=tooltip
        ).add_to(target_layer)

    regular_locations.add_to(location_map)
    joint_locations.add_to(location_map)

    folium.LayerControl(
        collapsed=False
    ).add_to(location_map)

    title_html = """
    <div style="
        position: fixed;
        top: 15px;
        left: 60px;
        z-index: 9999;
        background: white;
        padding: 15px 22px;
        border-radius: 8px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.15);
        font-family: Arial, sans-serif;
        pointer-events: none;
    ">
        <div style="
            font-size: 23px;
            font-weight: bold;
            color: #172554;
        ">
            RouteRescue
        </div>

        <div style="
            font-size: 15px;
            color: #334155;
            margin-top: 5px;
        ">
            Geographic Demand Locations
        </div>

        <div style="
            font-size: 12px;
            color: #64748b;
            margin-top: 5px;
        ">
            71 representative district points
        </div>
    </div>
    """

    location_map.get_root().html.add_child(
        folium.Element(title_html)
    )

    bounds = districts.total_bounds

    location_map.fit_bounds(
        [
            [bounds[1], bounds[0]],
            [bounds[3], bounds[2]]
        ],
        padding=(40, 40)
    )

    print("\n========== SAVING OUTPUTS ==========")

    csv_file = (
        processed_dir / "district_locations.csv"
    )

    locations.to_csv(
        csv_file,
        index=False
    )

    point_data = gpd.GeoDataFrame(
        locations,
        geometry=gpd.points_from_xy(
            locations["longitude"],
            locations["latitude"]
        ),
        crs="EPSG:4326"
    )

    geojson_file = (
        processed_dir / "district_locations.geojson"
    )

    point_data.to_file(
        geojson_file,
        driver="GeoJSON"
    )

    map_file = (
        output_dir / "district_locations_map.html"
    )

    location_map.save(str(map_file))

    print(f"Location dataset: {csv_file}")
    print(f"Geographic points: {geojson_file}")
    print(f"Interactive map: {map_file}")

    print("\n========== LOCATION GENERATION COMPLETE ==========")


if __name__ == "__main__":
    build_district_locations()
