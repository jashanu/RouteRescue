CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS districts (
    district_id INTEGER PRIMARY KEY,
    district_borough VARCHAR(50) NOT NULL,
    region_type VARCHAR(50) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    area_sq_km DOUBLE PRECISION NOT NULL,
    boundary GEOMETRY(MultiPolygon, 4326) NOT NULL,
    representative_point GEOMETRY(Point, 4326) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_district_boundary
ON districts USING GIST (boundary);

CREATE INDEX IF NOT EXISTS idx_district_point
ON districts USING GIST (representative_point);

-- Historical hourly demand
CREATE TABLE IF NOT EXISTS hourly_demand (
    datetime TIMESTAMP NOT NULL,
    borough VARCHAR(50) NOT NULL,
    incident_count INTEGER NOT NULL CHECK (incident_count >= 0),

    PRIMARY KEY (datetime, borough)
);

CREATE INDEX IF NOT EXISTS idx_hourly_demand_borough
ON hourly_demand (borough, datetime);


-- District-level demand forecasts
CREATE TABLE IF NOT EXISTS district_forecasts (
    datetime TIMESTAMP NOT NULL,
    district_id INTEGER NOT NULL,
    predicted_district_demand DOUBLE PRECISION NOT NULL,
    actual_district_demand INTEGER NOT NULL,
    historical_average DOUBLE PRECISION NOT NULL,

    PRIMARY KEY (datetime, district_id),

    FOREIGN KEY (district_id)
        REFERENCES districts(district_id),

    CHECK (predicted_district_demand >= 0),
    CHECK (actual_district_demand >= 0),
    CHECK (historical_average >= 0)
);

CREATE INDEX IF NOT EXISTS idx_forecasts_district
ON district_forecasts (district_id, datetime);


-- Estimated travel times between districts
CREATE TABLE IF NOT EXISTS travel_times (
    origin_district INTEGER NOT NULL,
    destination_district INTEGER NOT NULL,
    geodesic_distance_km DOUBLE PRECISION NOT NULL,
    estimated_road_distance_km DOUBLE PRECISION NOT NULL,
    estimated_travel_minutes DOUBLE PRECISION NOT NULL,

    PRIMARY KEY (origin_district, destination_district),

    FOREIGN KEY (origin_district)
        REFERENCES districts(district_id),

    FOREIGN KEY (destination_district)
        REFERENCES districts(district_id),

    CHECK (geodesic_distance_km >= 0),
    CHECK (estimated_road_distance_km >= 0),
    CHECK (estimated_travel_minutes > 0)
);
-- Historical EMS incidents
CREATE TABLE IF NOT EXISTS ems_incidents (
    incident_id BIGINT PRIMARY KEY,
    incident_datetime TIMESTAMP NOT NULL,
    borough VARCHAR(50) NOT NULL,
    district_id INTEGER,
    initial_call_type VARCHAR(50),
    final_call_type VARCHAR(50),
    initial_severity_level INTEGER,
    final_severity_level INTEGER,
    dispatch_response_seconds INTEGER,
    incident_response_seconds INTEGER,
    incident_travel_seconds INTEGER,

    FOREIGN KEY (district_id)
        REFERENCES districts(district_id)
);

CREATE INDEX IF NOT EXISTS idx_ems_datetime
ON ems_incidents (incident_datetime);

CREATE INDEX IF NOT EXISTS idx_ems_borough_datetime
ON ems_incidents (borough, incident_datetime);

CREATE INDEX IF NOT EXISTS idx_ems_district_datetime
ON ems_incidents (district_id, incident_datetime);