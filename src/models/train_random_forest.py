
from pathlib import Path
import time
import joblib
import pandas as pd
import numpy as np

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)


def train_random_forest():
    project_root = Path(__file__).resolve().parents[2]

    input_file = (
        project_root
        / "data"
        / "processed"
        / "forecasting_features.parquet"
    )

    output_dir = project_root / "data" / "processed"

    model_dir = project_root / "models"
    model_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING FORECASTING DATA ==========")

    df = pd.read_parquet(input_file)

    df = df.sort_values(
        ["datetime", "borough"]
    ).reset_index(drop=True)

    print(f"Total rows: {len(df):,}")

    # Encode categorical borough values
    print("\n========== ENCODING CATEGORICAL FEATURES ==========")

    df = pd.get_dummies(
        df,
        columns=["borough"],
        dtype=int
    )

    # Chronological split
    print("\n========== SPLITTING DATA ==========")

    train = df[
        df["datetime"] < "2018-01-01"
    ].copy()

    validation = df[
        (df["datetime"] >= "2018-01-01")
        & (df["datetime"] < "2018-07-01")
    ].copy()

    # Keep the test set untouched
    test = df[
        df["datetime"] >= "2018-07-01"
    ].copy()

    target = "incident_count"

    feature_columns = [
        column for column in df.columns
        if column not in ["datetime", target]
    ]

    X_train = train[feature_columns]
    y_train = train[target]

    X_validation = validation[feature_columns]
    y_validation = validation[target]

    print(f"Training rows: {len(train):,}")
    print(f"Validation rows: {len(validation):,}")
    print(f"Reserved test rows: {len(test):,}")
    print(f"Number of features: {len(feature_columns)}")

    # Initialize Random Forest
    print("\n========== TRAINING RANDOM FOREST ==========")

    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=15,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=-1,
        verbose=1
    )

    start_time = time.time()

    model.fit(X_train, y_train)

    training_time = time.time() - start_time

    print(f"\nTraining time: {training_time:.2f} seconds")

    # Generate validation predictions
    print("\n========== GENERATING PREDICTIONS ==========")

    predictions = model.predict(X_validation)

    mae = mean_absolute_error(
        y_validation, predictions
    )

    rmse = np.sqrt(
        mean_squared_error(y_validation, predictions)
    )

    r2 = r2_score(
        y_validation, predictions
    )

    print("\n========== RANDOM FOREST RESULTS ==========")

    print(f"MAE: {mae:.4f}")
    print(f"RMSE: {rmse:.4f}")
    print(f"R2: {r2:.4f}")

    # Compare against best baseline
    baseline_results = pd.read_csv(
        output_dir / "baseline_results.csv"
    )

    baseline_mae = baseline_results["MAE"].min()

    improvement = (
        (baseline_mae - mae) / baseline_mae
    ) * 100

    print("\n========== BASELINE COMPARISON ==========")

    print(f"Best baseline MAE: {baseline_mae:.4f}")
    print(f"Random Forest MAE: {mae:.4f}")
    print(f"MAE improvement: {improvement:.2f}%")

    if mae < baseline_mae:
        print("Random Forest outperformed the baseline.")
    else:
        print("Random Forest did not outperform the baseline.")

    # Analyze feature importance
    print("\n========== FEATURE IMPORTANCE ==========")

    feature_importance = pd.DataFrame({
        "feature": feature_columns,
        "importance": model.feature_importances_
    })

    feature_importance = feature_importance.sort_values(
        "importance",
        ascending=False
    ).reset_index(drop=True)

    print(
        feature_importance.head(15)
        .to_string(index=False)
    )

    # Save feature importance
    feature_importance.to_csv(
        output_dir / "random_forest_feature_importance.csv",
        index=False
    )

    # Save validation predictions
    prediction_results = validation[
        ["datetime", "incident_count"]
    ].copy()

    borough_columns = [
        column for column in feature_columns
        if column.startswith("borough_")
    ]

    prediction_results["borough"] = (
        validation[borough_columns]
        .idxmax(axis=1)
        .str.replace("borough_", "", regex=False)
    )

    prediction_results["predicted_count"] = predictions

    prediction_results["absolute_error"] = (
        prediction_results["incident_count"]
        - prediction_results["predicted_count"]
    ).abs()

    prediction_results.to_parquet(
        output_dir / "random_forest_predictions.parquet",
        index=False
    )

    # Save evaluation metrics
    results = pd.DataFrame([{
        "model": "Random Forest",
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "training_time_seconds": training_time,
        "baseline_improvement_percent": improvement
    }])

    results.to_csv(
        output_dir / "random_forest_results.csv",
        index=False
    )

    # Save model and feature configuration
    model_artifact = {
        "model": model,
        "feature_columns": feature_columns
    }

    model_path = model_dir / "random_forest.joblib"

    joblib.dump(model_artifact, model_path)

    print("\n========== MODEL SAVED ==========")
    print(model_path)

    print("\n========== TRAINING COMPLETE ==========")


if __name__ == "__main__":
    train_random_forest()
