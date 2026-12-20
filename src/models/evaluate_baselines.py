
from pathlib import Path
import pandas as pd
import numpy as np

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)


def evaluate_model(name, actual, predicted):
    mae = mean_absolute_error(actual, predicted)

    rmse = np.sqrt(
        mean_squared_error(actual, predicted)
    )

    r2 = r2_score(actual, predicted)

    return {
        "model": name,
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2
    }


def evaluate_baselines():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "forecasting_features.parquet"
    )

    output_file = (
        project_root
        / "data"
        / "processed"
        / "baseline_results.csv"
    )

    print("\n========== LOADING FORECASTING DATA ==========")

    df = pd.read_parquet(input_file)

    df = df.sort_values(
        ["datetime", "borough"]
    ).reset_index(drop=True)

    print(f"Total rows: {len(df):,}")

    print("\n========== SPLITTING DATA ==========")

    train = df[
        df["datetime"] < "2018-01-01"
    ].copy()

    validation = df[
        (df["datetime"] >= "2018-01-01")
        & (df["datetime"] < "2018-07-01")
    ].copy()

    test = df[
        df["datetime"] >= "2018-07-01"
    ].copy()

    for name, dataset in [
        ("Training", train),
        ("Validation", validation),
        ("Testing", test)
    ]:
        print(f"\n{name} set:")
        print(f"Rows: {len(dataset):,}")
        print(f"Start: {dataset['datetime'].min()}")
        print(f"End: {dataset['datetime'].max()}")

    actual = validation["incident_count"]

    results = []

    print("\n========== EVALUATING BASELINES ==========")

    # Baseline 1: Previous hour
    results.append(
        evaluate_model(
            "Persistence (1 hour)",
            actual,
            validation["lag_1"]
        )
    )

    # Baseline 2: Same hour yesterday
    results.append(
        evaluate_model(
            "Daily seasonal (24 hours)",
            actual,
            validation["lag_24"]
        )
    )

    # Baseline 3: Same hour last week
    results.append(
        evaluate_model(
            "Weekly seasonal (168 hours)",
            actual,
            validation["lag_168"]
        )
    )

    # Baseline 4: Previous 24-hour average
    results.append(
        evaluate_model(
            "Rolling average (24 hours)",
            actual,
            validation["rolling_mean_24"]
        )
    )

    # Baseline 5: Historical average
    # Calculated exclusively from training data
    historical_average = (
        train.groupby(
            ["borough", "day_of_week", "hour"]
        )["incident_count"]
        .mean()
        .reset_index(name="historical_prediction")
    )

    historical_validation = validation.merge(
        historical_average,
        on=["borough", "day_of_week", "hour"],
        how="left",
        validate="many_to_one"
    )

    # Fallback for any unseen combinations
    historical_validation["historical_prediction"] = (
        historical_validation["historical_prediction"]
        .fillna(train["incident_count"].mean())
    )

    results.append(
        evaluate_model(
            "Historical average",
            historical_validation["incident_count"],
            historical_validation["historical_prediction"]
        )
    )

    results_df = pd.DataFrame(results)

    results_df = results_df.sort_values(
        "MAE"
    ).reset_index(drop=True)

    print("\n========== BASELINE RESULTS ==========")

    print(
        results_df.round(4).to_string(index=False)
    )

    print("\n========== BEST BASELINE ==========")

    best_model = results_df.iloc[0]

    print(f"Model: {best_model['model']}")
    print(f"MAE: {best_model['MAE']:.4f}")
    print(f"RMSE: {best_model['RMSE']:.4f}")
    print(f"R2: {best_model['R2']:.4f}")

    results_df.to_csv(output_file, index=False)

    print("\n========== RESULTS SAVED ==========")
    print(output_file)


if __name__ == "__main__":
    evaluate_baselines()
