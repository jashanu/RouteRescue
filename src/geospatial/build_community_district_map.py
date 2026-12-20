
from pathlib import Path
import pandas as pd
import geopandas as gpd
import folium

from branca.colormap import linear


def build_community_district_map():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    boundary_file = (
        project_root
        / "data"
        / "external"
        / "geospatial"
        / "community_district_boundaries.geojson"
    )

    output_dir = project_root / "outputs" / "maps"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING GEOGRAPHIC DATA ==========")

    boundaries = gpd.read_file(boundary_file)
    boundaries = boundaries.to_crs(epsg=4326)

    boundaries["district_id"] = pd.to_numeric(
        boundaries["boro_cd"]
    ).astype(int)

    print(f"Geographic regions: {len(boundaries)}")

    print("\n========== LOADING DEMAND DATA ==========")

    demand = pd.read_csv(
        processed_dir / "community_district_demand.csv"
    )

    metadata = pd.read_csv(
        processed_dir / "district_metadata.csv"
    )

    print(f"Demand records: {len(demand)}")
    print(f"Metadata records: {len(metadata)}")

    print("\n========== JOINING GEOGRAPHIC DATA ==========")

    map_data = boundaries.merge(
        demand,
        on="district_id",
        how="left",
        validate="one_to_one"
    )

    map_data = map_data.merge(
        metadata,
        on="district_id",
        how="left",
        validate="one_to_one"
    )

    assert len(map_data) == 71

    assert map_data[
        [
            "total_incidents",
            "district_borough",
            "region_type"
        ]
    ].notna().all().all()

    print(f"Joined regions: {len(map_data)}")

    print(
        f"Total mapped incidents: "
        f"{map_data['total_incidents'].sum():,}"
    )

    print("\n========== CALCULATING GEOGRAPHIC AREA ==========")

    projected = map_data.to_crs(epsg=32618)

    map_data["area_sq_km"] = (
        projected.geometry.area / 1_000_000
    )

    assert (map_data["area_sq_km"] > 0).all()

    print("\n========== CALCULATING DEMAND METRICS ==========")

    total_hours = (
        pd.Timestamp("2019-01-01")
        - pd.Timestamp("2016-01-01")
    ).total_seconds() / 3600

    map_data["average_hourly_demand"] = (
        map_data["total_incidents"] / total_hours
    )

    map_data["incidents_per_sq_km"] = (
        map_data["total_incidents"]
        / map_data["area_sq_km"]
    )

    map_data["demand_percentage"] = (
        map_data["total_incidents"]
        / map_data["total_incidents"].sum()
        * 100
    )

    print("\nTop 10 regions by total demand:")

    print(
        map_data[
            [
                "district_id",
                "district_borough",
                "total_incidents",
                "average_hourly_demand"
            ]
        ]
        .sort_values("total_incidents", ascending=False)
        .head(10)
        .round(2)
        .to_string(index=False)
    )

    print("\nTop 10 regions by demand density:")

    print(
        map_data[
            [
                "district_id",
                "district_borough",
                "area_sq_km",
                "incidents_per_sq_km"
            ]
        ]
        .sort_values("incidents_per_sq_km", ascending=False)
        .head(10)
        .round(2)
        .to_string(index=False)
    )

    print("\n========== CREATING DISPLAY ATTRIBUTES ==========")

    map_data["display_total"] = (
        map_data["total_incidents"]
        .map(lambda x: f"{x:,.0f}")
    )

    map_data["display_hourly"] = (
        map_data["average_hourly_demand"]
        .map(lambda x: f"{x:.2f}")
    )

    map_data["display_area"] = (
        map_data["area_sq_km"]
        .map(lambda x: f"{x:.2f} km²")
    )

    map_data["display_density"] = (
        map_data["incidents_per_sq_km"]
        .map(lambda x: f"{x:,.0f}")
    )

    map_data["display_percentage"] = (
        map_data["demand_percentage"]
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
            NYC Community District Demand
        </div>

        <div style="
            font-size: 12px;
            color: #64748b;
            margin-top: 5px;
        ">
            71 geographic regions | 2016-2018
        </div>
    </div>
    """

    demand_map.get_root().html.add_child(
        folium.Element(title_html)
    )

    total_colormap = linear.YlOrRd_09.scale(
        0,
        150000
    )

    density_max = float(
        map_data["incidents_per_sq_km"].max()
    )

    density_colormap = linear.YlGnBu_09.scale(
        0,
        density_max
    )

    tooltip_fields = [
        "district_id",
        "district_borough",
        "region_type",
        "display_total",
        "display_hourly",
        "display_area",
        "display_density",
        "display_percentage"
    ]

    tooltip_aliases = [
        "District ID:",
        "Borough:",
        "Region type:",
        "Total incidents:",
        "Average hourly demand:",
        "Geographic area:",
        "Incidents per km²:",
        "Share of mapped demand:"
    ]

    def highlight_function(feature):

        return {
            "weight": 3,
            "color": "#0f172a",
            "fillOpacity": 0.95
        }

    def total_style(feature):

        properties = feature["properties"]

        return {
            "fillColor": total_colormap(
                properties["total_incidents"]
            ),
            "color": "#475569",
            "weight": 1,
            "fillOpacity": 0.85
        }

    def density_style(feature):

        properties = feature["properties"]

        return {
            "fillColor": density_colormap(
                properties["incidents_per_sq_km"]
            ),
            "color": "#475569",
            "weight": 1,
            "fillOpacity": 0.85
        }

    print("\n========== ADDING TOTAL DEMAND LAYER ==========")

    folium.GeoJson(
        data=map_data.to_json(),
        name="Total emergency demand",
        overlay=False,
        show=True,
        style_function=total_style,
        highlight_function=highlight_function,
        tooltip=folium.GeoJsonTooltip(
            fields=tooltip_fields,
            aliases=tooltip_aliases,
            sticky=True
        )
    ).add_to(demand_map)

    print("\n========== ADDING DEMAND DENSITY LAYER ==========")

    folium.GeoJson(
        data=map_data.to_json(),
        name="Emergency demand per km²",
        overlay=False,
        show=False,
        style_function=density_style,
        highlight_function=highlight_function,
        tooltip=folium.GeoJsonTooltip(
            fields=tooltip_fields,
            aliases=tooltip_aliases,
            sticky=True
        )
    ).add_to(demand_map)

    print("\n========== ADDING JOINT INTEREST AREAS ==========")

    joint_areas = map_data.loc[
        map_data["region_type"] == "Joint Interest Area"
    ]

    folium.GeoJson(
        data=joint_areas.to_json(),
        name="Highlight Joint Interest Areas",
        show=False,
        style_function=lambda feature: {
            "fillColor": "#a855f7",
            "color": "#581c87",
            "weight": 2,
            "fillOpacity": 0.65
        },
        tooltip=folium.GeoJsonTooltip(
            fields=tooltip_fields,
            aliases=tooltip_aliases
        )
    ).add_to(demand_map)

    print("\n========== ADDING MAP LEGENDS ==========")

    legend_html = f"""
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
        <b>Total EMS Incidents</b>

        <div style="
            height: 15px;
            margin-top: 8px;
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
        ">
            <span>0</span>
            <span>50K</span>
            <span>100K</span>
            <span>150K</span>
        </div>

        <hr>

        <b>Incidents per km²</b>

        <div style="
            height: 15px;
            margin-top: 8px;
            background: linear-gradient(
                to right,
                #ffffd9,
                #edf8b1,
                #c7e9b4,
                #7fcdbb,
                #41b6c4,
                #1d91c0,
                #225ea8,
                #253494,
                #081d58
            );
        "></div>

        <div style="
            display: flex;
            justify-content: space-between;
            font-size: 11px;
        ">
            <span>0</span>
            <span>{density_max / 2:,.0f}</span>
            <span>{density_max:,.0f}</span>
        </div>

        <hr>

        <div style="font-size: 12px;">
            <span style="color: #a855f7;">■</span>
            Joint Interest Areas
        </div>

        <div style="
            font-size: 11px;
            color: #64748b;
            margin-top: 10px;
        ">
            Switch between demand layers using
            the layer control.
        </div>
    </div>
    """

    demand_map.get_root().html.add_child(
        folium.Element(legend_html)
    )

    folium.LayerControl(
        collapsed=False
    ).add_to(demand_map)

    bounds = map_data.total_bounds

    demand_map.fit_bounds(
        [
            [bounds[1], bounds[0]],
            [bounds[3], bounds[2]]
        ],
        padding=(40, 40)
    )

    print("\n========== SAVING OUTPUTS ==========")

    map_file = (
        output_dir / "community_district_demand_map.html"
    )

    demand_map.save(str(map_file))

    geographic_file = (
        processed_dir / "community_district_demand.geojson"
    )

    map_data.to_file(
        geographic_file,
        driver="GeoJSON"
    )

    summary_file = (
        processed_dir / "community_district_demand_summary.csv"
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
    build_community_district_map()
