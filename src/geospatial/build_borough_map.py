
from pathlib import Path
import pandas as pd
import geopandas as gpd
import folium

from branca.colormap import linear


def build_borough_map():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    boundary_file = (
        project_root
        / "data"
        / "external"
        / "geospatial"
        / "borough_boundaries.geojson"
    )

    output_dir = project_root / "outputs" / "maps"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING GEOGRAPHIC BOUNDARIES ==========")

    boundaries = gpd.read_file(boundary_file)
    boundaries = boundaries.to_crs(epsg=4326)

    print(f"Borough boundaries: {len(boundaries)}")

    print("\n========== STANDARDIZING BOROUGH NAMES ==========")

    borough_mapping = {
        "Bronx": "BRONX",
        "Brooklyn": "BROOKLYN",
        "Manhattan": "MANHATTAN",
        "Queens": "QUEENS",
        "Staten Island": "RICHMOND / STATEN ISLAND"
    }

    boundaries["borough"] = (
        boundaries["boroname"].map(borough_mapping)
    )

    assert boundaries["borough"].notna().all()

    print("\n========== LOADING HISTORICAL DEMAND ==========")

    hourly_demand = pd.read_parquet(
        processed_dir / "hourly_demand.parquet"
    )

    demand_summary = (
        hourly_demand.groupby("borough")
        .agg(
            total_incidents=("incident_count", "sum"),
            average_hourly_demand=("incident_count", "mean"),
            peak_hourly_demand=("incident_count", "max")
        )
        .reset_index()
    )

    total_incidents = demand_summary["total_incidents"].sum()

    demand_summary["demand_percentage"] = (
        demand_summary["total_incidents"]
        / total_incidents
        * 100
    )

    print(f"Total incidents: {total_incidents:,}")

    print(
        demand_summary.round(2)
        .to_string(index=False)
    )

    print("\n========== LOADING MODEL PERFORMANCE ==========")

    model_results = pd.read_csv(
        processed_dir / "borough_test_results.csv"
    )

    model_results = model_results[
        ["borough", "MAE", "RMSE", "R2", "WAPE"]
    ]

    print("\n========== JOINING GEOGRAPHIC DATA ==========")

    map_data = boundaries.merge(
        demand_summary,
        on="borough",
        how="left",
        validate="one_to_one"
    )

    map_data = map_data.merge(
        model_results,
        on="borough",
        how="left",
        validate="one_to_one"
    )

    required_columns = [
        "total_incidents",
        "average_hourly_demand",
        "demand_percentage",
        "MAE",
        "WAPE"
    ]

    missing_values = (
        map_data[required_columns].isna().sum().sum()
    )

    print(f"Joined geographic records: {len(map_data)}")
    print(f"Missing joined values: {missing_values}")

    assert len(map_data) == 5
    assert missing_values == 0

    print("\n========== CREATING DISPLAY ATTRIBUTES ==========")

    map_data["display_total"] = (
        map_data["total_incidents"]
        .map(lambda x: f"{x:,.0f}")
    )

    map_data["display_hourly"] = (
        map_data["average_hourly_demand"]
        .map(lambda x: f"{x:.2f}")
    )

    map_data["display_percentage"] = (
        map_data["demand_percentage"]
        .map(lambda x: f"{x:.2f}%")
    )

    map_data["display_mae"] = (
        map_data["MAE"]
        .map(lambda x: f"{x:.2f}")
    )

    map_data["display_wape"] = (
        map_data["WAPE"]
        .map(lambda x: f"{x:.2f}%")
    )

    print("\n========== BUILDING INTERACTIVE MAP ==========")

    demand_map = folium.Map(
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

        .borough-label {
            background: transparent;
            border: none;
            box-shadow: none;
        }
    </style>
    """

    demand_map.get_root().header.add_child(
        folium.Element(map_css)
    )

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
            NYC Emergency Demand Analysis
        </div>

        <div style="
            font-size: 12px;
            color: #64748b;
            margin-top: 5px;
        ">
            Historical EMS incidents | 2016-2018
        </div>
    </div>
    """

    demand_map.get_root().html.add_child(
        folium.Element(title_html)
    )

    colormap = linear.YlOrRd_09.scale(
        0,
        1500000
    )

    def style_function(feature):

        demand = feature["properties"]["total_incidents"]

        return {
            "fillColor": colormap(demand),
            "color": "#475569",
            "weight": 1.5,
            "fillOpacity": 0.85
        }

    def highlight_function(feature):

        return {
            "weight": 3,
            "color": "#0f172a",
            "fillOpacity": 0.95
        }

    folium.GeoJson(
        data=map_data.to_json(),
        name="Historical EMS Demand",
        style_function=style_function,
        highlight_function=highlight_function,
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "boroname",
                "display_total",
                "display_hourly",
                "display_percentage",
                "display_mae",
                "display_wape"
            ],
            aliases=[
                "Borough:",
                "Total incidents:",
                "Average hourly demand:",
                "Share of mapped NYC demand:",
                "Forecast MAE:",
                "Forecast WAPE:"
            ],
            sticky=True
        )
    ).add_to(demand_map)

    print("\n========== ADDING BOROUGH LABELS ==========")

    for _, row in map_data.iterrows():

        label_point = row.geometry.representative_point()

        label_html = f"""
        <div style="
            font-family: Arial, sans-serif;
            font-size: 13px;
            font-weight: bold;
            color: #172554;
            text-align: center;
            white-space: nowrap;
            text-shadow:
                -1px -1px 2px white,
                1px 1px 2px white;
            pointer-events: none;
        ">
            {row['boroname']}
        </div>
        """

        folium.Marker(
            location=[
                label_point.y,
                label_point.x
            ],
            icon=folium.DivIcon(
                html=label_html,
                icon_size=(140, 24),
                icon_anchor=(70, 12),
                class_name="borough-label"
            ),
            interactive=False
        ).add_to(demand_map)

    print("\n========== ADDING MAP LEGEND ==========")

    legend_html = """
    <div style="
        position: fixed;
        bottom: 35px;
        right: 25px;
        z-index: 9999;
        background: white;
        padding: 15px;
        border-radius: 8px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.15);
        font-family: Arial, sans-serif;
        width: 250px;
    ">
        <div style="
            font-weight: bold;
            font-size: 14px;
            margin-bottom: 10px;
        ">
            Total EMS Incidents
        </div>

        <div style="
            height: 15px;
            border-radius: 3px;
            background: linear-gradient(
                to right,
                #ffffcc,
                #ffeda0,
                #fed976,
                #feb24c,
                #fd8d3c,
                #fc4e2a,
                #e31a1c,
                #bd0026,
                #800026
            );
        "></div>

        <div style="
            display: flex;
            justify-content: space-between;
            font-size: 11px;
            margin-top: 5px;
        ">
            <span>0</span>
            <span>500K</span>
            <span>1M</span>
            <span>1.5M</span>
        </div>

        <div style="
            font-size: 11px;
            color: #64748b;
            margin-top: 10px;
        ">
            Darker colors indicate higher historical
            emergency demand.
        </div>
    </div>
    """

    demand_map.get_root().html.add_child(
        folium.Element(legend_html)
    )

    demand_map.fit_bounds(
        [
            [
                map_data.total_bounds[1],
                map_data.total_bounds[0]
            ],
            [
                map_data.total_bounds[3],
                map_data.total_bounds[2]
            ]
        ],
        padding=(40, 40)
    )

    print("\n========== SAVING OUTPUTS ==========")

    map_file = output_dir / "borough_demand_map.html"

    demand_map.save(str(map_file))

    geographic_file = (
        processed_dir / "borough_demand.geojson"
    )

    map_data.to_file(
        geographic_file,
        driver="GeoJSON"
    )

    summary_file = (
        processed_dir / "borough_demand_summary.csv"
    )

    map_data.drop(columns=["geometry"]).to_csv(
        summary_file,
        index=False
    )

    print(f"Interactive map: {map_file}")
    print(f"Geographic dataset: {geographic_file}")
    print(f"Demand summary: {summary_file}")

    print("\n========== MAP GENERATION COMPLETE ==========")


if __name__ == "__main__":
    build_borough_map()
