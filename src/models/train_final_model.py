
from pathlib import Path
import time
import joblib
import pandas as pd
import numpy as np

from xgboost import XGBRegressor

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)


def calculate_metrics(name, actual, predicted):

    return {
        "model": name,
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": np.sqrt(
            mean_squared_error(actual, predicted)
        ),
        "R2": r2_score(actual, predicted),
        "WAPE": (
            np.abs(
                np.asarray(actual) - np.asarray(predicted)
            ).sum()
            / np.abs(np.asarray(actual)).sum()
        ) * 100
    }


def train_final_model():

    project_root = Path(__file__).resolve().parents[2]

    output_dir = project_root / "data" / "processed"

    input_file = (
        output_dir / "forecasting_features_clean.parquet"
    )

    model_dir = project_root / "models"
    model_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING CLEAN DATA ==========")

    df = pd.read_parquet(input_file)

    df = df.sort_values(
        ["datetime", "borough"]
    ).reset_index(drop=True)

    print(f"Total observations: {len(df):,}")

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

    development = pd.concat(
        [train, validation],
        ignore_index=True
    )

    print(f"Training rows: {len(train):,}")
    print(f"Validation rows: {len(validation):,}")
    print(f"Testing rows: {len(test):,}")
    print(f"Development rows: {len(development):,}")

    print("\n========== ENCODING FEATURES ==========")

    def encode_features(dataset):

        features = dataset.drop(
            columns=["datetime", "incident_count"]
        )

        return pd.get_dummies(
            features,
            columns=["borough"],
            dtype=int
        )

    X_train = encode_features(train)

    feature_columns = X_train.columns.tolist()

    X_validation = encode_features(validation).reindex(
        columns=feature_columns,
        fill_value=0
    )

    X_development = encode_features(development).reindex(
        columns=feature_columns,
        fill_value=0
    )

    X_test = encode_features(test).reindex(
        columns=feature_columns,
        fill_value=0
    )

    y_train = train["incident_count"]
    y_validation = validation["incident_count"]
    y_development = development["incident_count"]
    y_test = test["incident_count"]

    print(f"Number of features: {len(feature_columns)}")

    print("\n========== SELECTING BOOSTING ROUNDS ==========")

    parameters = {
        "objective": "reg:squarederror",
        "learning_rate": 0.05,
        "max_depth": 6,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "random_state": 42,
        "n_jobs": -1,
        "tree_method": "hist",
        "eval_metric": "mae"
    }

    selection_model = XGBRegressor(
        **parameters,
        n_estimators=500,
        early_stopping_rounds=30
    )

    selection_model.fit(
        X_train,
        y_train,
        eval_set=[(X_validation, y_validation)],
        verbose=50
    )

    best_rounds = selection_model.best_iteration + 1

    print(f"\nSelected boosting rounds: {best_rounds}")

    validation_predictions = np.maximum(
        selection_model.predict(X_validation),
        0
    )

    validation_metrics = calculate_metrics(
        "XGBoost",
        y_validation,
        validation_predictions
    )

    print("\n========== CLEAN VALIDATION RESULTS ==========")

    for metric, value in validation_metrics.items():
        if metric != "model":
            print(f"{metric}: {value:.4f}")

    print("\n========== TRAINING FINAL MODEL ==========")

    final_model = XGBRegressor(
        **parameters,
        n_estimators=best_rounds
    )

    start_time = time.time()

    final_model.fit(
        X_development,
        y_development
    )

    training_time = time.time() - start_time

    print(f"Training time: {training_time:.2f} seconds")

    print("\n========== EVALUATING TEST BASELINES ==========")

    results = []

    baseline_features = {
        "Persistence (1 hour)": "lag_1",
        "Daily seasonal (24 hours)": "lag_24",
        "Weekly seasonal (168 hours)": "lag_168",
        "Rolling average (24 hours)": "rolling_mean_24"
    }

    for name, column in baseline_features.items():

        results.append(
            calculate_metrics(
                name,
                y_test,
                test[column]
            )
        )

    # Historical baseline learned from development data
    historical_average = (
        development.groupby(
            ["borough", "day_of_week", "hour"]
        )["incident_count"]
        .mean()
        .reset_index(name="historical_prediction")
    )

    historical_test = test.merge(
        historical_average,
        on=["borough", "day_of_week", "hour"],
        how="left",
        validate="many_to_one"
    )

    historical_test["historical_prediction"] = (
        historical_test["historical_prediction"]
        .fillna(y_development.mean())
    )

    results.append(
        calculate_metrics(
            "Historical average",
            historical_test["incident_count"],
            historical_test["historical_prediction"]
        )
    )

    print("\n========== FINAL TEST PREDICTIONS ==========")

    predictions = np.maximum(
        final_model.predict(X_test),
        0
    )

    final_metrics = calculate_metrics(
        "Final XGBoost",
        y_test,
        predictions
    )

    results.append(final_metrics)

    results_df = pd.DataFrame(results)

    results_df = results_df.sort_values(
        "MAE"
    ).reset_index(drop=True)

    print("\n========== FINAL TEST RESULTS ==========")

    print(
        results_df.round(4).to_string(index=False)
    )

    best_baseline_mae = results_df.loc[
        results_df["model"] != "Final XGBoost",
        "MAE"
    ].min()

    improvement = (
        (best_baseline_mae - final_metrics["MAE"])
        / best_baseline_mae
    ) * 100

    print("\n========== BASELINE COMPARISON ==========")

    print(f"Best baseline MAE: {best_baseline_mae:.4f}")
    print(f"Final model MAE: {final_metrics['MAE']:.4f}")
    print(f"MAE improvement: {improvement:.2f}%")

    print("\n========== BOROUGH-LEVEL EVALUATION ==========")

    prediction_results = test[
        ["datetime", "borough", "incident_count"]
    ].copy()

    prediction_results["predicted_count"] = predictions

    prediction_results["absolute_error"] = (
        prediction_results["incident_count"]
        - prediction_results["predicted_count"]
    ).abs()

    borough_results = []

    for borough, group in prediction_results.groupby(
        "borough"
    ):

        metrics = calculate_metrics(
            borough,
            group["incident_count"],
            group["predicted_count"]
        )

        metrics["average_hourly_demand"] = (
            group["incident_count"].mean()
        )

        metrics["observations"] = len(group)

        borough_results.append(metrics)

    borough_results_df = pd.DataFrame(
        borough_results
    ).rename(columns={"model": "borough"})

    print(
        borough_results_df.round(4)
        .to_string(index=False)
    )

    print("\n========== SAVING FINAL ARTIFACTS ==========")

    results_df.to_csv(
        output_dir / "final_test_results.csv",
        index=False
    )

    borough_results_df.to_csv(
        output_dir / "borough_test_results.csv",
        index=False
    )

    prediction_results.to_parquet(
        output_dir / "final_test_predictions.parquet",
        index=False
    )

    feature_importance = pd.DataFrame({
        "feature": feature_columns,
        "importance": final_model.feature_importances_
    }).sort_values(
        "importance",
        ascending=False
    )

    feature_importance.to_csv(
        output_dir / "final_feature_importance.csv",
        index=False
    )

    model_artifact = {
        "model": final_model,
        "feature_columns": feature_columns,
        "best_rounds": best_rounds,
        "forecast_horizon_hours": 1,
        "training_end": development["datetime"].max(),
        "test_metrics": final_metrics,
        "baseline_improvement_percent": improvement,
        "training_time_seconds": training_time
    }

    model_path = model_dir / "final_demand_model.joblib"

    joblib.dump(model_artifact, model_path)

    print(f"Final model saved: {model_path}")

    print("\n========== FINAL TRAINING COMPLETE ==========")


if __name__ == "__main__":
    train_final_model()
