
from pathlib import Path
import json

import folium
import geopandas as gpd
import pandas as pd


def build_optimization_map():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    optimization_dir = (
        project_root / "outputs" / "optimization"
    )

    maps_dir = project_root / "outputs" / "maps"

    maps_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING GEOGRAPHIC BOUNDARIES ==========")

    districts = gpd.read_file(
        processed_dir / "community_district_demand.geojson"
    )

    districts["district_id"] = (
        districts["district_id"].astype(int)
    )

    districts = districts.to_crs("EPSG:4326")

    print(f"Geographic regions: {len(districts)}")

    print("\n========== LOADING OPTIMIZATION RESULTS ==========")

    coverage = pd.read_csv(
        optimization_dir / "optimized_region_coverage.csv"
    )

    selected = pd.read_csv(
        optimization_dir / "selected_ambulance_locations.csv"
    )

    with open(
        optimization_dir / "optimization_summary.json"
    ) as file:

        summary = json.load(file)

    print(f"Coverage records: {len(coverage)}")

    print(f"Selected ambulance locations: {len(selected)}")

    print(
        f"Scenario datetime: "
        f"{summary['scenario_datetime']}"
    )

    print("\n========== MERGING GEOGRAPHIC RESULTS ==========")

    coverage["district_id"] = (
        coverage["district_id"].astype(int)
    )

    coverage_columns = [
        "district_id",
        "predicted_demand",
        "actual_demand",
        "covered",
        "nearest_selected_district",
        "nearest_travel_minutes",
        "selected_location"
    ]

    map_data = districts.merge(
        coverage[coverage_columns],
        on="district_id",
        how="left",
        validate="one_to_one"
    )

    assert len(map_data) == len(districts)

    assert map_data["predicted_demand"].notna().all()

    assert map_data["covered"].notna().all()

    for column in ["covered", "selected_location"]:

        map_data[column] = (
            map_data[column]
            .astype(str)
            .str.lower()
            .map({
                "true": True,
                "false": False,
                "1": True,
                "0": False
            })
        )

        assert map_data[column].notna().all()

    map_data["coverage_status"] = (
        map_data["covered"].map({
            True: "Covered",
            False: "Uncovered"
        })
    )

    map_data["ambulance_status"] = (
        map_data["selected_location"].map({
            True: "Ambulance positioned here",
            False: "No ambulance positioned here"
        })
    )

    numeric_columns = [
        "predicted_demand",
        "actual_demand",
        "nearest_travel_minutes"
    ]

    map_data[numeric_columns] = (
        map_data[numeric_columns].round(2)
    )

    covered_count = int(map_data["covered"].sum())

    uncovered_count = len(map_data) - covered_count

    assert covered_count == summary["covered_regions"]

    assert set(
        selected["district_id"].astype(int)
    ) == set(
        map_data.loc[
            map_data["selected_location"],
            "district_id"
        ]
    )

    print(f"Covered regions: {covered_count}")

    print(f"Uncovered regions: {uncovered_count}")

    print("\n========== CREATING INTERACTIVE MAP ==========")

    optimization_map = folium.Map(
        location=[40.7128, -73.95],
        zoom_start=10,
        tiles=None,
        control_scale=True
    )

    background_html = """
    <style>
        .leaflet-container {
            background: #e8eff5 !important;
        }
    </style>
    """

    optimization_map.get_root().html.add_child(
        folium.Element(background_html)
    )

    # ==========================================
    # DISTRICT COVERAGE LAYER
    # ==========================================

    def coverage_style(feature):

        covered = feature["properties"]["covered"]

        return {
            "fillColor": (
                "#22c55e" if covered else "#ef4444"
            ),
            "color": "#334155",
            "weight": 1,
            "fillOpacity": 0.65
        }

    folium.GeoJson(
        map_data,
        name="District coverage",
        style_function=coverage_style,
        highlight_function=lambda feature: {
            "weight": 3,
            "color": "#0f172a",
            "fillOpacity": 0.85
        },
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "district_id",
                "district_borough",
                "region_type",
                "coverage_status",
                "predicted_demand",
                "actual_demand",
                "nearest_selected_district",
                "nearest_travel_minutes",
                "ambulance_status"
            ],
            aliases=[
                "District:",
                "Borough:",
                "Region type:",
                "Coverage:",
                "Predicted hourly demand:",
                "Actual historical demand:",
                "Nearest ambulance district:",
                "Simulated travel time (min):",
                "Allocation:"
            ],
            sticky=True,
            localize=True
        )
    ).add_to(optimization_map)

    # ==========================================
    # AMBULANCE LOCATION LAYER
    # ==========================================

    print("\n========== ADDING AMBULANCE LOCATIONS ==========")

    ambulance_layer = folium.FeatureGroup(
        name="Selected ambulance locations"
    )

    for _, row in selected.iterrows():

        district_id = int(row["district_id"])

        borough = row["district_borough"]

        predicted_demand = row[
            "predicted_local_demand"
        ]

        popup_html = f"""
        <div style="font-family: Arial; width: 230px;">
            <h3 style="color: #2563eb;">
                Ambulance Location
            </h3>

            <b>District:</b> {district_id}<br>
            <b>Borough:</b> {borough}<br>
            <b>Ambulances:</b> 1<br>
            <b>Predicted local demand:</b>
            {predicted_demand:.2f}<br><br>

            <small>
                Simulated placement location.
                Not an actual ambulance station.
            </small>
        </div>
        """

        folium.Marker(
            location=[
                row["latitude"],
                row["longitude"]
            ],
            tooltip=f"Ambulance - District {district_id}",
            popup=folium.Popup(
                popup_html,
                max_width=300
            ),
            icon=folium.Icon(
                color="blue",
                icon="ambulance",
                prefix="fa"
            )
        ).add_to(ambulance_layer)

    ambulance_layer.add_to(optimization_map)

    # ==========================================
    # SUMMARY PANEL
    # ==========================================

    print("\n========== ADDING SUMMARY PANEL ==========")

    predicted_coverage = summary[
        "predicted_demand_coverage_percentage"
    ]

    actual_coverage = summary[
        "actual_historical_demand_coverage_percentage"
    ]

    geographic_coverage = summary[
        "geographic_coverage_percentage"
    ]

    travel_time = summary[
        "weighted_nearest_travel_minutes"
    ]

    fleet_size = summary[
        "number_of_ambulances"
    ]

    threshold = summary[
        "coverage_threshold_minutes"
    ]

    summary_html = f"""
    <div style="
        position: fixed;
        top: 15px;
        left: 55px;
        z-index: 9999;
        width: 300px;
        max-width: 70vw;
        max-height: 75vh;
        overflow-y: auto;
        background: white;
        padding: 20px;
        border-radius: 12px;
        box-shadow: 0 4px 18px rgba(0,0,0,0.18);
        font-family: Arial, sans-serif;
        color: #0f172a;
    ">

        <div style="
            font-size: 24px;
            font-weight: bold;
            color: #2563eb;
        ">
            RouteRescue
        </div>

        <div style="
            color: #64748b;
            font-size: 12px;
            margin-top: 4px;
        ">
            Emergency Response Planning Simulator
        </div>

        <hr>

        <div style="font-size: 13px;">
            <b>Scenario:</b>
            {summary['scenario_datetime']}<br>

            <b>Solver:</b>
            {summary['solver_status']}<br>

            <b>Ambulances:</b>
            {fleet_size}<br>

            <b>Coverage threshold:</b>
            {threshold} minutes
        </div>

        <hr>

        <div style="color: #64748b; font-size: 12px;">
            Predicted Demand Coverage
        </div>

        <div style="
            font-size: 32px;
            font-weight: bold;
            color: #16a34a;
        ">
            {predicted_coverage:.2f}%
        </div>

        <div style="
            color: #64748b;
            font-size: 12px;
            margin-top: 12px;
        ">
            Historical Demand Coverage
        </div>

        <div style="
            font-size: 26px;
            font-weight: bold;
            color: #16a34a;
        ">
            {actual_coverage:.2f}%
        </div>

        <hr>

        <div style="font-size: 13px; line-height: 1.8;">
            <b>Covered regions:</b>
            {covered_count}/{len(map_data)}<br>

            <b>Region coverage:</b>
            {geographic_coverage:.2f}%<br>

            <b>Weighted travel time:</b>
            {travel_time:.2f} min
        </div>

        <hr>

        <div style="
            font-size: 10px;
            color: #64748b;
        ">
            Historical planning simulation only.
            Travel times and ambulance locations
            are simulated.
        </div>

    </div>
    """

    optimization_map.get_root().html.add_child(
        folium.Element(summary_html)
    )

    # ==========================================
    # MAP LEGEND
    # ==========================================

    legend_html = """
    <div style="
        position: fixed;
        bottom: 35px;
        right: 20px;
        z-index: 9999;
        background: white;
        padding: 15px;
        border-radius: 10px;
        box-shadow: 0 3px 12px rgba(0,0,0,0.15);
        font-family: Arial, sans-serif;
        font-size: 13px;
        color: #0f172a;
    ">

        <b>Map Legend</b>

        <div style="margin-top: 10px;">
            <span style="
                display: inline-block;
                width: 16px;
                height: 16px;
                background: #22c55e;
                margin-right: 8px;
            "></span>
            Covered district
        </div>

        <div style="margin-top: 8px;">
            <span style="
                display: inline-block;
                width: 16px;
                height: 16px;
                background: #ef4444;
                margin-right: 8px;
            "></span>
            Uncovered district
        </div>

        <div style="margin-top: 8px;">
            <span style="
                display: inline-block;
                width: 16px;
                height: 16px;
                background: #2563eb;
                border-radius: 50%;
                margin-right: 8px;
            "></span>
            Ambulance location
        </div>

    </div>
    """

    optimization_map.get_root().html.add_child(
        folium.Element(legend_html)
    )

    folium.LayerControl(
        position="topright",
        collapsed=False
    ).add_to(optimization_map)

    min_lon, min_lat, max_lon, max_lat = (
        map_data.total_bounds
    )

    optimization_map.fit_bounds([
        [min_lat, min_lon],
        [max_lat, max_lon]
    ])

    # ==========================================
    # SAVE OUTPUTS
    # ==========================================

    print("\n========== SAVING OPTIMIZATION MAP ==========")

    map_path = maps_dir / "ambulance_optimization_map.html"

    optimization_map.save(str(map_path))

    geojson_path = (
        processed_dir / "optimized_district_coverage.geojson"
    )

    map_data.to_file(
        geojson_path,
        driver="GeoJSON"
    )

    print(f"Interactive map: {map_path}")

    print(f"Coverage GeoJSON: {geojson_path}")

    print("\n========== OPTIMIZATION MAP COMPLETE ==========")


if __name__ == "__main__":
    build_optimization_map()
