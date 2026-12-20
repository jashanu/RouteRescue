
from pathlib import Path
import time
import json
import joblib
import pandas as pd
import numpy as np

from xgboost import XGBRegressor

from sklearn.model_selection import (
    RandomizedSearchCV,
    TimeSeriesSplit
)

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)


def tune_xgboost():
    project_root = Path(__file__).resolve().parents[2]

    output_dir = project_root / "data" / "processed"
    input_file = output_dir / "forecasting_features.parquet"

    model_dir = project_root / "models"
    model_dir.mkdir(parents=True, exist_ok=True)

    print("\n========== LOADING DATA ==========")

    df = pd.read_parquet(input_file)

    df = df.sort_values(
        ["datetime", "borough"]
    ).reset_index(drop=True)

    df = pd.get_dummies(
        df,
        columns=["borough"],
        dtype=int
    )

    train = df[
        df["datetime"] < "2018-01-01"
    ].copy().reset_index(drop=True)

    validation = df[
        (df["datetime"] >= "2018-01-01")
        & (df["datetime"] < "2018-07-01")
    ].copy()

    feature_columns = [
        column for column in df.columns
        if column not in ["datetime", "incident_count"]
    ]

    X_train = train[feature_columns]
    y_train = train["incident_count"]

    X_validation = validation[feature_columns]
    y_validation = validation["incident_count"]

    print(f"Training rows: {len(train):,}")
    print(f"Validation rows: {len(validation):,}")

    print("\n========== CREATING TIME-SERIES FOLDS ==========")

    # Split unique timestamps rather than individual rows
    unique_hours = train["datetime"].unique()

    time_split = TimeSeriesSplit(n_splits=4)

    cv_splits = []

    for fold, (train_hours, val_hours) in enumerate(
        time_split.split(unique_hours),
        start=1
    ):
        train_timestamps = unique_hours[train_hours]
        val_timestamps = unique_hours[val_hours]

        train_indices = np.flatnonzero(
            train["datetime"].isin(train_timestamps)
        )

        val_indices = np.flatnonzero(
            train["datetime"].isin(val_timestamps)
        )

        cv_splits.append(
            (train_indices, val_indices)
        )

        print(f"\nFold {fold}")
        print(f"Training rows: {len(train_indices):,}")
        print(f"Validation rows: {len(val_indices):,}")

        print(
            f"Training end: "
            f"{train_timestamps[-1]}"
        )

        print(
            f"Validation start: "
            f"{val_timestamps[0]}"
        )

    print("\n========== DEFINING SEARCH SPACE ==========")

    param_distributions = {
        "n_estimators": [150, 250, 350, 500],
        "learning_rate": [0.01, 0.03, 0.05, 0.1],
        "max_depth": [3, 4, 5, 6, 8],
        "min_child_weight": [1, 3, 5, 10],
        "subsample": [0.7, 0.8, 0.9, 1.0],
        "colsample_bytree": [0.7, 0.8, 0.9, 1.0],
        "reg_alpha": [0, 0.01, 0.1, 1],
        "reg_lambda": [1, 2, 5, 10]
    }

    model = XGBRegressor(
        objective="reg:squarederror",
        tree_method="hist",
        random_state=42,
        n_jobs=2
    )

    search = RandomizedSearchCV(
        estimator=model,
        param_distributions=param_distributions,
        n_iter=25,
        scoring="neg_mean_absolute_error",
        cv=cv_splits,
        random_state=42,
        n_jobs=4,
        verbose=2,
        refit=True
    )

    print("\n========== STARTING HYPERPARAMETER SEARCH ==========")

    start_time = time.time()

    search.fit(X_train, y_train)

    training_time = time.time() - start_time

    print("\n========== BEST PARAMETERS ==========")

    for parameter, value in search.best_params_.items():
        print(f"{parameter}: {value}")

    print(
        f"\nBest cross-validation MAE: "
        f"{-search.best_score_:.4f}"
    )

    print(f"Search time: {training_time:.2f} seconds")

    best_model = search.best_estimator_

    print("\n========== EVALUATING TUNED MODEL ==========")

    predictions = np.maximum(
        best_model.predict(X_validation),
        0
    )

    mae = mean_absolute_error(
        y_validation,
        predictions
    )

    rmse = np.sqrt(
        mean_squared_error(
            y_validation,
            predictions
        )
    )

    r2 = r2_score(
        y_validation,
        predictions
    )

    print(f"Validation MAE: {mae:.4f}")
    print(f"Validation RMSE: {rmse:.4f}")
    print(f"Validation R2: {r2:.4f}")

    original_results = pd.read_csv(
        output_dir / "xgboost_results.csv"
    )

    original_mae = original_results["MAE"].iloc[0]

    improvement = (
        (original_mae - mae) / original_mae
    ) * 100

    print("\n========== MODEL COMPARISON ==========")

    print(f"Original XGBoost MAE: {original_mae:.4f}")
    print(f"Tuned XGBoost MAE: {mae:.4f}")
    print(f"Improvement: {improvement:.2f}%")

    if mae < original_mae:
        print("Tuned model outperformed original model.")
    else:
        print("Original model remains better.")

    print("\n========== SAVING RESULTS ==========")

    cv_results = pd.DataFrame(search.cv_results_)

    cv_results = cv_results.sort_values(
        "rank_test_score"
    )

    cv_results.to_csv(
        output_dir / "xgboost_tuning_results.csv",
        index=False
    )

    results = pd.DataFrame([{
        "model": "Tuned XGBoost",
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "cv_mae": -search.best_score_,
        "training_time_seconds": training_time,
        "improvement_percent": improvement
    }])

    results.to_csv(
        output_dir / "tuned_xgboost_results.csv",
        index=False
    )

    with open(
        model_dir / "xgboost_best_params.json",
        "w"
    ) as file:
        json.dump(
            search.best_params_,
            file,
            indent=4
        )

    joblib.dump(
        {
            "model": best_model,
            "feature_columns": feature_columns
        },
        model_dir / "tuned_xgboost.joblib"
    )

    print("\n========== TUNING COMPLETE ==========")


if __name__ == "__main__":
    tune_xgboost()
