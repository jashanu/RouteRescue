
# RouteRescue

### Emergency Medical Services Demand Forecasting & Ambulance Allocation Optimization

RouteRescue is an end-to-end machine learning and geospatial decision-support platform that analyzes historical emergency medical service demand, forecasts hourly incident volumes, and optimizes simulated ambulance placement across New York City.

The platform integrates data engineering, machine learning, mathematical optimization, spatial databases, REST APIs, and an interactive web dashboard.

## Key Results

| Metric | Result |
|---|---:|
| Historical EMS incidents | 4,435,579 |
| Geographic regions | 71 |
| Ambulance candidate locations | 59 |
| Borough forecasting MAE | 4.96 incidents/hour |
| Borough forecasting R² | 0.8888 |
| MAE improvement over historical baseline | 5.84% |
| Optimization scenarios evaluated | 360 |
| Allocation strategy evaluations | 1,800 |
| Coverage improvement over random allocation | 22.24 percentage points |
| Automated API tests passed | 31/31 |

## Features

- Historical EMS demand analytics across NYC's five boroughs.
- Hourly demand forecasting using XGBoost.
- Interactive geographic visualizations of 71 regions.
- District-level demand estimation.
- Ambulance placement optimization using Google OR-Tools.
- Comparison of five ambulance allocation strategies.
- Configurable fleet sizes and coverage thresholds.
- PostgreSQL and PostGIS spatial database integration.
- REST API with automated integration tests.
- Interactive React and TypeScript dashboard.
- Lazy-loaded frontend pages for improved initial loading performance.

## System Architecture

```mermaid
flowchart TD
    A[NYC Open Data - FDNY EMS] --> B[Data Processing and Validation]
    B --> C[Feature Engineering]
    B --> D[Geospatial Analysis]
    C --> E[XGBoost Forecasting]
    E --> F[District Demand Estimation]
    D --> G[Travel Time Matrix]
    F --> H[OR-Tools Optimization]
    G --> H
    B --> I[(PostgreSQL / PostGIS)]
    F --> I
    G --> I
    I --> J[FastAPI Backend]
    H --> J
    J --> K[React Dashboard]
```

## Technology Stack

| Component | Technologies |
|---|---|
| Programming Languages | Python, TypeScript, SQL |
| Machine Learning | XGBoost, scikit-learn |
| Optimization | Google OR-Tools, CP-SAT |
| Data Engineering | pandas, NumPy, PyArrow, Parquet |
| Geospatial Analysis | GeoPandas, Shapely, PyProj, Folium |
| Database | PostgreSQL, PostGIS |
| Backend | FastAPI, SQLAlchemy, Psycopg |
| Frontend | React, Vite, Tailwind CSS |
| Visualization | Recharts, Leaflet |
| Testing | Pytest, ESLint |
| Version Control | Git, GitHub |

## Dataset

RouteRescue uses historical FDNY EMS incident dispatch data from NYC Open Data, covering January 2016 through December 2018.

| Year | Incidents |
|---|---:|
| 2016 | 1,441,211 |
| 2017 | 1,463,446 |
| 2018 | 1,530,922 |
| **Total** | **4,435,579** |

### Data Processing

The data engineering pipeline included:

- Historical data acquisition through the NYC Open Data API.
- Parquet-based storage and schema standardization.
- Duplicate detection and incident ID validation.
- Missing value analysis.
- Timestamp standardization.
- Hourly demand aggregation.
- Geographic identifier validation.
- Daylight saving time anomaly handling.
- Historical lag and rolling-window feature engineering.

The combined dataset contained 31 attributes and was validated to contain no duplicate or missing incident IDs.

## Machine Learning

Three years of historical demand were used to develop and evaluate hourly borough-level forecasting models.

### Feature Engineering

- Hour of day and day of week.
- Month and weekend indicators.
- Historical demand lags.
- Rolling means and standard deviations.
- Cyclical time features.
- Borough indicators.

### Model Development

Random Forest and XGBoost models were trained and compared against historical and seasonal forecasting baselines.

A chronological data split was used to preserve temporal ordering:

| Dataset | Period |
|---|---|
| Training | January 2016 - December 2017 |
| Validation | January 2018 - June 2018 |
| Testing | July 2018 - December 2018 |

### Final Test Results

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| **XGBoost** | **4.9617** | **6.5786** | **0.8888** |
| Historical Average | 5.2694 | 7.1428 | 0.8689 |
| Persistence | 7.0335 | 9.2670 | 0.7793 |
| Weekly Seasonal | 7.1360 | 9.5584 | 0.7652 |
| Daily Seasonal | 7.5512 | 10.1401 | 0.7358 |
| Rolling Average | 10.1471 | 13.0334 | 0.5634 |

XGBoost reduced borough-level MAE by 5.84% compared with the strongest historical baseline.

The final model achieved a weighted absolute percentage error (WAPE) of 14.17%.

### District-Level Forecasting

Borough forecasts were distributed across 71 geographic regions using historical spatial and temporal demand profiles.

A total of 301,537 district-level forecasts were generated across 4,247 historical test hours.

At the district level, the historical average achieved slightly lower MAE, while XGBoost-based estimates achieved lower RMSE.

## Geospatial Analysis

The geospatial pipeline integrates NYC borough and community district boundaries with historical EMS incident data.

The spatial dataset includes:

- 59 community districts.
- 12 joint interest areas.
- 71 representative geographic locations.
- 5,041 origin-destination combinations.
- Geodesic distance and estimated travel-time matrices.

Approximately 99% of historical incidents contained geographically matching district identifiers.

Representative points were validated to lie within their corresponding geographic boundaries.

### Travel-Time Estimation

Estimated travel times were generated using the following simulation assumptions:

| Parameter | Value |
|---|---:|
| Road distance multiplier | 1.4 |
| Average travel speed | 30 km/h |
| Local movement and overhead | 3 minutes |

These estimates are used exclusively for historical planning simulations and do not represent real-time road conditions.

## Ambulance Allocation Optimization

RouteRescue formulates ambulance placement as a maximum coverage location problem.

The objective is to maximize expected EMS demand coverage while satisfying fleet size and geographic coverage constraints.

The optimization engine uses Google OR-Tools CP-SAT to select ambulance placement locations from 59 candidate community districts.

### Allocation Strategies

Five allocation strategies were implemented and evaluated:

- OR-Tools optimization.
- Greedy coverage.
- Historical demand ranking.
- Predicted demand ranking.
- Random allocation.

### Experimental Configuration

| Parameter | Configuration |
|---|---|
| Historical hours sampled | 20 |
| Fleet sizes | 5, 10, 20 |
| Coverage thresholds | 10, 15, 20 minutes |
| Demand sources | XGBoost and historical average |
| Total scenarios | 360 |
| Total strategy evaluations | 1,800 |

### Average Historical Demand Coverage

Results across 180 matched XGBoost-based planning scenarios:

| Allocation Strategy | Coverage |
|---|---:|
| **OR-Tools Optimization** | **81.22%** |
| Greedy Coverage | 80.13% |
| Historical Demand Ranking | 62.75% |
| XGBoost Demand Ranking | 61.88% |
| Random Allocation | 58.98% |

OR-Tools improved simulated historical demand coverage by 22.24 percentage points compared with random allocation.

All 360 solver runs returned feasible or optimal solutions, with 25% proven optimal under the one-second solver time limit.

The improvement specifically attributable to XGBoost rather than historical demand estimates was small, indicating that spatial optimization was the primary source of coverage improvements.

### Example Optimization Scenario

| Parameter | Result |
|---|---:|
| Historical scenario | July 2, 2018, 2 PM |
| Available ambulances | 10 |
| Coverage threshold | 15 minutes |
| Predicted demand coverage | 92.48% |
| Historical demand coverage | 95.63% |
| Covered geographic regions | 59/71 |

These results represent simulated geographic demand coverage, not observed improvements in real-world emergency response times.

## Database

PostgreSQL and PostGIS provide relational and spatial data storage.

The database contains:

| Dataset | Records |
|---|---:|
| Historical EMS incidents | 4,435,579 |
| Geographic districts | 71 |
| Hourly demand observations | 131,520 |
| District forecasts | 301,537 |
| Travel-time combinations | 5,041 |

The application uses a separate database role with restricted permissions to separate application access from administrative operations.

Database credentials are managed through environment variables.

## Dashboard

The interactive web dashboard contains five main pages.

### Overview

Displays system statistics, historical incident volumes, and key performance indicators.

### Demand Analytics

Provides interactive visualizations of historical demand patterns by hour, weekday, month, year, and borough.

### Geographic Analysis

Visualizes geographic regions, historical demand, and spatial demand density.

### Demand Forecasting

Displays historical test-period XGBoost forecasts and district-level demand estimates for selected timestamps.

### Optimization

Allows users to configure ambulance fleet sizes, coverage thresholds, demand sources, and optimization algorithms.

Results include coverage metrics, selected locations, geographic coverage maps, and comparisons between allocation strategies.

## Project Structure

```text
route_rescue/
├── backend/          # FastAPI REST API
├── database/         # Database schema and import scripts
├── data/             # Raw, external and processed data
├── docs/             # Project documentation
├── frontend/         # React and TypeScript application
├── models/           # Trained model artifacts
├── notebooks/        # Exploratory analysis
├── outputs/          # Generated maps and evaluation results
├── src/
│   ├── data/         # Data acquisition and validation
│   ├── features/     # Feature engineering
│   ├── models/       # Model training and evaluation
│   ├── geospatial/   # Spatial analysis
│   └── optimization/# Ambulance allocation algorithms
├── tests/            # Automated API tests
├── .env.example      # Environment configuration template
├── .gitignore
├── requirements.txt
└── README.md
```

Raw datasets, generated model artifacts, build outputs, and credentials are excluded from version control.

## Running Locally

### Prerequisites

- Python 3.13
- Node.js 22
- PostgreSQL 17
- PostGIS
- Git

Docker is not required.

### 1. Set Up the Python Environment

From the project root:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure the Database

Create a PostgreSQL database named `route_rescue`.

Enable PostGIS:

```sql
CREATE EXTENSION IF NOT EXISTS postgis;
```

Apply the database schema located in:

```text
database/schema.sql
```

Configure an application database role named `route_rescue_app` with the necessary restricted read permissions.

Create a local environment configuration:

```powershell
Copy-Item .env.example .env
```

Update `.env` with your local PostgreSQL credentials.

The required environment variables are:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=route_rescue
DB_USER=postgres
DB_PASSWORD=your_database_password
APP_DB_USER=route_rescue_app
APP_DB_PASSWORD=your_application_password
```

Never commit the `.env` file to version control.

### 3. Prepare and Import Data

Raw datasets and generated artifacts are not included in the repository.

Use the data acquisition, feature engineering, forecasting, and geospatial scripts located in `src/` to generate the required datasets.

Once the required processed datasets have been generated, import them into PostgreSQL:

```powershell
python -m database.import_districts
python -m database.import_processed_data
python -m database.import_ems_incidents
```

Verify the database connections:

```powershell
python -m database.connection
python -m database.app_connection
```

### 4. Start the Backend

From the project root:

```powershell
python -m uvicorn backend.main:app --reload
```

Available endpoints:

- Backend: http://127.0.0.1:8000
- Health check: http://127.0.0.1:8000/api/health
- API documentation: http://127.0.0.1:8000/docs

### 5. Start the Frontend

Open a separate terminal:

```powershell
cd frontend
npm install
npm run dev
```

Access the dashboard at:

http://localhost:5173

### 6. Production Build

From the frontend directory:

```powershell
npm run build
npm run preview
```

The production preview is available at:

http://localhost:4173

The backend and database must remain running.

## Testing

The backend includes 31 automated API integration tests covering:

- Database connectivity.
- Demand analytics endpoints.
- Geographic data endpoints.
- Forecast retrieval.
- Optimization algorithms.
- Strategy comparisons.
- Invalid request handling.
- Input validation.

### Backend Tests

```powershell
python -m pytest tests/test_api.py -v
```

All 31 API tests passed in the local development environment.

### Frontend Checks

```powershell
cd frontend
npm run lint
npm run build
```

The frontend successfully passed ESLint and production build checks.

## Performance Optimization

The application uses:

- Parquet-based historical data storage.
- Batch processing for large datasets.
- Precomputed geographic travel-time matrices.
- Database-backed analytics and forecasts.
- Configurable optimization solver time limits.
- Lazy-loaded React dashboard pages.
- Frontend code splitting.

Frontend code splitting reduced the main JavaScript bundle from approximately 1,043 KB to 337 KB, a reduction of approximately 68%.

This reduction applies to the main bundle rather than the total size of all generated JavaScript assets.

## Limitations

RouteRescue is a historical research and planning simulation, not a live emergency dispatch system.

- The historical dataset covers NYC from 2016 to 2018.
- Forecasts are evaluated on historical observations rather than live incident feeds.
- Travel times are estimated using simplified geographic assumptions rather than actual road routing.
- Ambulance availability, simultaneous incidents, hospital capacity, and repositioning costs are not explicitly modeled.
- Geographic demand coverage does not guarantee that an ambulance can respond to every incident within the specified threshold.
- District-level demand estimates rely on historical spatial distribution patterns.
- Time-limited optimization runs are not always proven optimal.
- Applying RouteRescue to other cities would require appropriate local datasets and geographic boundaries.

## Future Improvements

- Road-network-based travel-time estimation.
- Real-time traffic and weather integration.
- Dynamic ambulance availability simulation.
- Capacity-aware resource allocation.
- Direct district-level demand forecasting.
- Forecast uncertainty estimation.
- Support for additional cities.
- Automated deployment and continuous integration.

## Data Source

NYC Open Data — Fire Department of New York (FDNY) EMS Incident Dispatch Data.

https://opendata.cityofnewyork.us/

## Disclaimer

RouteRescue was developed as an independent educational and portfolio project. It is not affiliated with FDNY or the City of New York and is not intended for operational emergency response decisions.
