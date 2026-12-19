"""UCI ingestion, chronological model training, and evaluation artifacts."""
from pathlib import Path
import json
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from src.features import ROOT, features


def load_hourly() -> pd.Series:
    source = ROOT / "data" / "household_power_consumption.txt"
    if not source.is_file():
        raise FileNotFoundError(
            "Expected data/household_power_consumption.txt. "
            "Extract it from the bundled UCI archive before training."
        )

    frame = pd.read_csv(
        source,
        sep=";",
        na_values="?",
        usecols=["Date", "Time", "Global_active_power"],
        low_memory=False,
    )
    frame["timestamp"] = pd.to_datetime(
        frame["Date"].astype(str) + " " + frame["Time"].astype(str),
        dayfirst=True,
        errors="coerce",
    )
    frame["kw"] = pd.to_numeric(frame["Global_active_power"], errors="coerce")
    hourly = (
        frame.dropna(subset=["timestamp"])
        .set_index("timestamp")["kw"]
        .sort_index()
        .resample("h")
        .mean()
        .interpolate(limit=3)
        .dropna()
    )
    if hourly.empty:
        raise ValueError("The source dataset did not contain usable hourly observations.")
    return hourly.rename("consumption_kw")


def make_models():
    return {
        "Random Forest": RandomForestRegressor(
            n_estimators=100,
            max_depth=12,
            min_samples_leaf=3,
            n_jobs=-1,
            random_state=42,
        ),
        "MLP Regressor": make_pipeline(
            StandardScaler(),
            MLPRegressor(
                hidden_layer_sizes=(64, 32),
                early_stopping=True,
                max_iter=250,
                random_state=42,
                learning_rate_init=0.001,
            ),
        ),
    }


def score(actual, predicted):
    return {
        "MAE_kW": float(mean_absolute_error(actual, predicted)),
        "RMSE_kW": float(mean_squared_error(actual, predicted) ** 0.5),
        "R2": float(r2_score(actual, predicted)),
    }


def train():
    hourly = load_hourly()
    hourly = hourly.iloc[-min(len(hourly), 35_000):]

    eligible_index = hourly.index[168:]
    feature_frame = features(eligible_index, hourly).dropna()
    target = hourly.reindex(feature_frame.index)

    count = len(feature_frame)
    train_end = int(count * 0.70)
    validation_end = int(count * 0.85)
    if train_end < 1 or validation_end <= train_end or validation_end >= count:
        raise ValueError("Not enough eligible observations for chronological train/validation/test splits.")

    X_train, y_train = feature_frame.iloc[:train_end], target.iloc[:train_end]
    X_validation, y_validation = (
        feature_frame.iloc[train_end:validation_end],
        target.iloc[train_end:validation_end],
    )
    X_test, y_test = feature_frame.iloc[validation_end:], target.iloc[validation_end:]

    validation_metrics = {}
    fit_times = {}
    for name, estimator in make_models().items():
        started = time.perf_counter()
        estimator.fit(X_train, y_train)
        fit_times[name] = time.perf_counter() - started
        validation_metrics[name] = score(y_validation, estimator.predict(X_validation))

    selected = min(
        validation_metrics,
        key=lambda name: validation_metrics[name]["MAE_kW"],
    )

    # Refit candidates on train + validation only; keep the final test untouched.
    X_fit, y_fit = feature_frame.iloc[:validation_end], target.iloc[:validation_end]
    final_models = make_models()
    rows = []
    fitted = {}
    for name, estimator in final_models.items():
        started = time.perf_counter()
        estimator.fit(X_fit, y_fit)
        fit_times[name] = round(time.perf_counter() - started, 2)
        prediction = estimator.predict(X_test)
        rows.append(
            {
                "model": name,
                **score(y_test, prediction),
                "fit_seconds": fit_times[name],
                "validation_MAE_kW": validation_metrics[name]["MAE_kW"],
            }
        )
        fitted[name] = estimator

    baseline = X_test["lag_24"].to_numpy()
    rows.append(
        {
            "model": "Previous-day baseline",
            **score(y_test, baseline),
            "fit_seconds": 0,
            "validation_MAE_kW": float(
                mean_absolute_error(y_validation, X_validation["lag_24"])
            ),
        }
    )

    (ROOT / "models").mkdir(parents=True, exist_ok=True)
    (ROOT / "outputs").mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "estimator": fitted[selected],
            "features": list(feature_frame.columns),
            "model_name": selected,
            "version": "1.0",
        },
        ROOT / "models" / "forecast.joblib",
    )

    selected_prediction = fitted[selected].predict(X_test)
    pd.DataFrame(
        {
            "timestamp": X_test.index,
            "actual_kw": y_test.to_numpy(),
            "predicted_kw": selected_prediction,
        }
    ).to_csv(ROOT / "outputs" / "test_predictions.csv", index=False)
    hourly.rename_axis("timestamp").to_csv(ROOT / "data" / "hourly_energy.csv")

    result = {
        "rows_hourly": len(hourly),
        "test_rows": len(X_test),
        "train_rows": len(X_train),
        "validation_rows": len(X_validation),
        "selected": selected,
        "selection": (
            "lowest validation MAE among Random Forest and MLP; "
            "final test was not used for selection"
        ),
        "validation_metrics": validation_metrics,
        "metrics": rows,
        "start": str(hourly.index.min()),
        "end": str(hourly.index.max()),
        "unit": "kW average demand",
    }
    (ROOT / "outputs" / "metrics.json").write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    train()
