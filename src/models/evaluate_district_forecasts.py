
from pathlib import Path

import pandas as pd
import numpy as np

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)


TEST_START = "2018-07-01"
TEST_END = "2019-01-01"


def calculate_metrics(actual, predicted):

    actual = np.asarray(actual)
    predicted = np.asarray(predicted)

    total_actual = np.abs(actual).sum()

    return {
        "MAE": mean_absolute_error(
            actual, predicted
        ),
        "RMSE": np.sqrt(
            mean_squared_error(actual, predicted)
        ),
        "R2": r2_score(actual, predicted),
        "WAPE": (
            np.abs(actual - predicted).sum()
            / total_actual * 100
            if total_actual > 0
            else np.nan
        )
    }


def evaluate_district_forecasts():

    project_root = Path(__file__).resolve().parents[2]

    processed_dir = project_root / "data" / "processed"

    print("\n========== LOADING BOROUGH FORECASTS ==========")

    forecasts = pd.read_parquet(
        processed_dir / "final_test_predictions.parquet"
    )

    forecasts["datetime"] = pd.to_datetime(
        forecasts["datetime"]
    )

    print(f"Borough forecasts: {len(forecasts):,}")

    assert not forecasts.duplicated(
        ["datetime", "borough"]
    ).any()

    assert forecasts["predicted_count"].ge(0).all()

    print("\n========== LOADING DISTRICT PROFILES ==========")

    profiles = pd.read_parquet(
        processed_dir / "district_demand_profiles.parquet"
    )

    metadata = pd.read_csv(
        processed_dir / "district_metadata.csv"
    )

    print(f"Demand profiles: {len(profiles):,}")
    print(f"Geographic regions: {len(metadata)}")

    print("\n========== EXTRACTING TIME FEATURES ==========")

    forecasts["hour"] = forecasts["datetime"].dt.hour

    forecasts["day_of_week"] = (
        forecasts["datetime"].dt.day_of_week
    )

    print("\n========== DISTRIBUTING BOROUGH FORECASTS ==========")

    district_forecasts = forecasts.merge(
        profiles[
            [
                "district_id",
                "district_borough",
                "region_type",
                "day_of_week",
                "hour",
                "demand_proportion"
            ]
        ],
        left_on=[
            "borough",
            "day_of_week",
            "hour"
        ],
        right_on=[
            "district_borough",
            "day_of_week",
            "hour"
        ],
        how="left"
    )

    assert district_forecasts[
        "district_id"
    ].notna().all()

    district_forecasts["predicted_district_demand"] = (
        district_forecasts["predicted_count"]
        * district_forecasts["demand_proportion"]
    )

    print(
        f"District forecasts generated: "
        f"{len(district_forecasts):,}"
    )

    print("\n========== VALIDATING FORECAST DISTRIBUTION ==========")

    distributed_totals = (
        district_forecasts.groupby(
            ["datetime", "borough"]
        )["predicted_district_demand"]
        .sum()
        .reset_index()
    )

    validation = forecasts.merge(
        distributed_totals,
        on=["datetime", "borough"],
        validate="one_to_one"
    )

    preserved = np.allclose(
        validation["predicted_count"],
        validation["predicted_district_demand"]
    )

    print(f"Borough forecasts preserved: {preserved}")

    assert preserved

    assert district_forecasts[
        "predicted_district_demand"
    ].ge(0).all()

    assert not district_forecasts.duplicated(
        ["datetime", "district_id"]
    ).any()

    unique_hours = forecasts["datetime"].nunique()

    assert len(district_forecasts) == (
        unique_hours * len(metadata)
    )

    print(f"Unique forecast hours: {unique_hours:,}")

    print("\n========== LOADING ACTUAL HISTORICAL INCIDENTS ==========")

    incidents = pd.read_parquet(
        processed_dir / "fdny_ems_2016_2018.parquet",
        columns=[
            "incident_datetime",
            "borough",
            "communitydistrict"
        ]
    )

    incidents["incident_datetime"] = pd.to_datetime(
        incidents["incident_datetime"],
        errors="coerce"
    )

    assert incidents["incident_datetime"].notna().all()

    incidents = incidents.loc[
        (
            incidents["incident_datetime"]
            >= pd.Timestamp(TEST_START)
        )
        & (
            incidents["incident_datetime"]
            < pd.Timestamp(TEST_END)
        )
    ].copy()

    print(f"Historical test incidents: {len(incidents):,}")

    incidents["district_id"] = pd.to_numeric(
        incidents["communitydistrict"],
        errors="coerce"
    ).astype("Int64")

    incidents["datetime"] = (
        incidents["incident_datetime"].dt.floor("h")
    )

    print("\n========== ALIGNING TEST HOURS ==========")

    valid_hours = forecasts["datetime"].unique()

    incidents = incidents.loc[
        incidents["datetime"].isin(valid_hours)
    ].copy()

    print(f"Incidents in evaluated hours: {len(incidents):,}")

    print("\n========== FILTERING GEOGRAPHIC RECORDS ==========")

    valid_ids = set(metadata["district_id"])

    valid = incidents["district_id"].isin(valid_ids)

    print(
        f"Missing or invalid district records: "
        f"{(~valid).sum():,}"
    )

    incidents = incidents.loc[valid].copy()

    incidents = incidents.merge(
        metadata[
            [
                "district_id",
                "district_borough"
            ]
        ],
        on="district_id",
        how="left",
        validate="many_to_one"
    )

    consistent = (
        incidents["borough"]
        == incidents["district_borough"]
    ).fillna(False)

    print(
        f"Conflicting borough records: "
        f"{(~consistent).sum():,}"
    )

    incidents = incidents.loc[consistent].copy()

    print(
        f"Valid evaluation incidents: "
        f"{len(incidents):,}"
    )

    print("\n========== CALCULATING ACTUAL DISTRICT DEMAND ==========")

    actual_counts = (
        incidents.groupby(
            ["datetime", "district_id"]
        )
        .size()
        .reset_index(name="actual_district_demand")
    )

    district_forecasts = district_forecasts.merge(
        actual_counts,
        on=["datetime", "district_id"],
        how="left",
        validate="one_to_one"
    )

    district_forecasts["actual_district_demand"] = (
        district_forecasts["actual_district_demand"]
        .fillna(0)
        .astype(int)
    )

    assert (
        district_forecasts["actual_district_demand"].sum()
        == len(incidents)
    )

    print("\n========== BUILDING HISTORICAL BASELINE ==========")

    # Number of historical occurrences of each weekday/hour
    # in the development period.

    development_hours = pd.date_range(
        start="2016-01-01",
        end="2018-06-30 23:00:00",
        freq="h"
    )

    calendar = pd.DataFrame({
        "datetime": development_hours
    })

    calendar["hour"] = calendar["datetime"].dt.hour

    calendar["day_of_week"] = (
        calendar["datetime"].dt.day_of_week
    )

    hour_counts = (
        calendar.groupby(
            ["day_of_week", "hour"]
        )
        .size()
        .reset_index(name="historical_hours")
    )

    baseline = profiles.merge(
        hour_counts,
        on=["day_of_week", "hour"],
        validate="many_to_one"
    )

    baseline["historical_average"] = (
        baseline["incident_count"]
        / baseline["historical_hours"]
    )

    district_forecasts = district_forecasts.merge(
        baseline[
            [
                "district_id",
                "day_of_week",
                "hour",
                "historical_average"
            ]
        ],
        on=[
            "district_id",
            "day_of_week",
            "hour"
        ],
        how="left",
        validate="many_to_one"
    )

    assert district_forecasts[
        "historical_average"
    ].notna().all()

    print("\n========== EVALUATING DISTRICT FORECASTS ==========")

    actual = district_forecasts[
        "actual_district_demand"
    ]

    predicted = district_forecasts[
        "predicted_district_demand"
    ]

    historical = district_forecasts[
        "historical_average"
    ]

    results = pd.DataFrame([
        {
            "model": "XGBoost + district profiles",
            **calculate_metrics(actual, predicted)
        },
        {
            "model": "District historical average",
            **calculate_metrics(actual, historical)
        }
    ])

    results = results.sort_values("MAE")

    print(
        results.round(4)
        .to_string(index=False)
    )

    model_mae = mean_absolute_error(
        actual, predicted
    )

    baseline_mae = mean_absolute_error(
        actual, historical
    )

    improvement = (
        (baseline_mae - model_mae)
        / baseline_mae * 100
    )

    print("\n========== BASELINE COMPARISON ==========")

    print(f"Historical baseline MAE: {baseline_mae:.4f}")

    print(f"District forecast MAE: {model_mae:.4f}")

    print(f"MAE improvement: {improvement:.2f}%")

    print("\n========== BOROUGH-LEVEL EVALUATION ==========")

    borough_results = []

    for borough, group in district_forecasts.groupby(
        "borough"
    ):

        borough_results.append({
            "borough": borough,
            **calculate_metrics(
                group["actual_district_demand"],
                group["predicted_district_demand"]
            ),
            "average_actual_demand": (
                group["actual_district_demand"].mean()
            ),
            "observations": len(group)
        })

    borough_results = pd.DataFrame(borough_results)

    print(
        borough_results.round(4)
        .to_string(index=False)
    )

    print("\n========== INDIVIDUAL DISTRICT EVALUATION ==========")

    district_results = []

    for district_id, group in district_forecasts.groupby(
        "district_id"
    ):

        district_results.append({
            "district_id": district_id,
            "borough": group["borough"].iloc[0],
            "region_type": group["region_type"].iloc[0],
            **calculate_metrics(
                group["actual_district_demand"],
                group["predicted_district_demand"]
            ),
            "average_actual_demand": (
                group["actual_district_demand"].mean()
            ),
            "average_predicted_demand": (
                group["predicted_district_demand"].mean()
            ),
            "observations": len(group)
        })

    district_results = pd.DataFrame(district_results)

    print("\nTop 10 districts by average actual demand:")

    print(
        district_results.nlargest(
            10, "average_actual_demand"
        ).round(4).to_string(index=False)
    )

    print("\n========== CALCULATING FORECAST ERRORS ==========")

    district_forecasts["absolute_error"] = np.abs(
        district_forecasts["actual_district_demand"]
        - district_forecasts["predicted_district_demand"]
    )

    district_forecasts = district_forecasts[
        [
            "datetime",
            "borough",
            "district_id",
            "region_type",
            "demand_proportion",
            "predicted_count",
            "predicted_district_demand",
            "actual_district_demand",
            "historical_average",
            "absolute_error"
        ]
    ].sort_values(
        ["datetime", "district_id"]
    )

    print("\n========== SAVING OUTPUTS ==========")

    district_forecasts.to_parquet(
        processed_dir / "district_test_predictions.parquet",
        index=False
    )

    results.to_csv(
        processed_dir / "district_test_results.csv",
        index=False
    )

    borough_results.to_csv(
        processed_dir / "district_borough_test_results.csv",
        index=False
    )

    district_results.to_csv(
        processed_dir / "individual_district_test_results.csv",
        index=False
    )

    print(
        f"Total district predictions saved: "
        f"{len(district_forecasts):,}"
    )

    print("Saved: district_test_predictions.parquet")
    print("Saved: district_test_results.csv")
    print("Saved: district_borough_test_results.csv")
    print("Saved: individual_district_test_results.csv")

    print("\n========== DISTRICT EVALUATION COMPLETE ==========")


if __name__ == "__main__":
    evaluate_district_forecasts()
