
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


def train_xgboost():
    project_root = Path(__file__).resolve().parents[2]

    output_dir = project_root / "data" / "processed"
    input_file = output_dir / "forecasting_features.parquet"

    model_dir = project_root / "models"
    model_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING FORECASTING DATA ==========")

    df = pd.read_parquet(input_file)

    df = df.sort_values(
        ["datetime", "borough"]
    ).reset_index(drop=True)

    print(f"Total rows: {len(df):,}")

    print("\n========== ENCODING CATEGORICAL FEATURES ==========")

    df = pd.get_dummies(
        df,
        columns=["borough"],
        dtype=int
    )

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

    print("\n========== TRAINING XGBOOST ==========")

    model = XGBRegressor(
        objective="reg:squarederror",
        n_estimators=500,
        learning_rate=0.05,
        max_depth=6,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        n_jobs=-1,
        tree_method="hist",
        eval_metric="mae",
        early_stopping_rounds=30
    )

    start_time = time.time()

    model.fit(
        X_train,
        y_train,
        eval_set=[(X_validation, y_validation)],
        verbose=50
    )

    training_time = time.time() - start_time

    print(f"\nTraining time: {training_time:.2f} seconds")
    print(f"Best iteration: {model.best_iteration}")

    print("\n========== GENERATING PREDICTIONS ==========")

    predictions = model.predict(X_validation)

    # Incident counts cannot be negative
    predictions = np.maximum(predictions, 0)

    mae = mean_absolute_error(
        y_validation, predictions
    )

    rmse = np.sqrt(
        mean_squared_error(y_validation, predictions)
    )

    r2 = r2_score(
        y_validation, predictions
    )

    print("\n========== XGBOOST RESULTS ==========")

    print(f"MAE: {mae:.4f}")
    print(f"RMSE: {rmse:.4f}")
    print(f"R2: {r2:.4f}")

    print("\n========== MODEL COMPARISON ==========")

    baseline_results = pd.read_csv(
        output_dir / "baseline_results.csv"
    )

    rf_results = pd.read_csv(
        output_dir / "random_forest_results.csv"
    )

    baseline_mae = baseline_results["MAE"].min()
    rf_mae = rf_results["MAE"].iloc[0]

    baseline_improvement = (
        (baseline_mae - mae) / baseline_mae
    ) * 100

    rf_improvement = (
        (rf_mae - mae) / rf_mae
    ) * 100

    print(f"Best baseline MAE: {baseline_mae:.4f}")
    print(f"Random Forest MAE: {rf_mae:.4f}")
    print(f"XGBoost MAE: {mae:.4f}")

    print(
        f"Improvement over baseline: "
        f"{baseline_improvement:.2f}%"
    )

    print(
        f"Improvement over Random Forest: "
        f"{rf_improvement:.2f}%"
    )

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

    feature_importance.to_csv(
        output_dir / "xgboost_feature_importance.csv",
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
        output_dir / "xgboost_predictions.parquet",
        index=False
    )

    # Save evaluation results
    results = pd.DataFrame([{
        "model": "XGBoost",
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "training_time_seconds": training_time,
        "best_iteration": model.best_iteration,
        "baseline_improvement_percent": baseline_improvement,
        "rf_improvement_percent": rf_improvement
    }])

    results.to_csv(
        output_dir / "xgboost_results.csv",
        index=False
    )

    model_artifact = {
        "model": model,
        "feature_columns": feature_columns
    }

    model_path = model_dir / "xgboost.joblib"

    joblib.dump(model_artifact, model_path)

    print("\n========== MODEL SAVED ==========")
    print(model_path)

    print("\n========== TRAINING COMPLETE ==========")


if __name__ == "__main__":
    train_xgboost()
