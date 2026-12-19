"""Flask API for the packaged household-energy forecasting model.

Runtime data/model artifacts are loaded once at process startup. Uploads are
validated in memory only; they never modify the packaged training data/model.
"""
from __future__ import annotations

# Keep native math libraries from oversubscribing the small Render Free instance.
# These must be set before NumPy / scikit-learn are imported.
import os

for _variable in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ.setdefault(_variable, "1")

import json
import logging
import threading
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from src.features import ROOT, features

MAX_UPLOAD_BYTES = 16 * 1024 * 1024
MAX_UPLOAD_ROWS = 250_000
MIN_VALID_UPLOAD_ROWS = 200
ALLOWED_HORIZONS = frozenset({1, 6, 24, 168})

MODEL_PATH = ROOT / "models" / "forecast.joblib"
METRICS_PATH = ROOT / "outputs" / "metrics.json"
HISTORY_PATH = ROOT / "data" / "hourly_energy.csv"
PREDICTIONS_PATH = ROOT / "outputs" / "test_predictions.csv"

logger = logging.getLogger(__name__)
MODEL_LOCK = threading.Lock()


def _limit_estimator_parallelism(estimator: Any) -> None:
    """Prevent an all-core training setting from leaking into hosted inference."""
    candidates = [estimator]
    named_steps = getattr(estimator, "named_steps", None)
    if named_steps:
        candidates.extend(named_steps.values())

    for candidate in candidates:
        if hasattr(candidate, "n_jobs"):
            candidate.n_jobs = 1


def _load_runtime_artifacts():
    """Load and validate read-only deployment artifacts exactly once."""
    required = (MODEL_PATH, METRICS_PATH, HISTORY_PATH, PREDICTIONS_PATH)
    missing = [str(path.relative_to(ROOT)) for path in required if not path.is_file()]
    if missing:
        raise RuntimeError("Required runtime artifact(s) missing: " + ", ".join(missing))

    bundle = joblib.load(MODEL_PATH)
    if not isinstance(bundle, dict) or not callable(getattr(bundle.get("estimator"), "predict", None)):
        raise RuntimeError("models/forecast.joblib does not contain a usable estimator.")

    feature_names = bundle.get("features")
    if not isinstance(feature_names, list) or not feature_names or not all(
        isinstance(name, str) for name in feature_names
    ):
        raise RuntimeError("Saved model feature manifest is missing or invalid.")

    metrics_data = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    if not isinstance(metrics_data, dict) or not isinstance(metrics_data.get("metrics"), list):
        raise RuntimeError("outputs/metrics.json is missing its model metrics.")

    raw_history = pd.read_csv(HISTORY_PATH)
    if not {"timestamp", "consumption_kw"}.issubset(raw_history.columns):
        raise RuntimeError("Hourly history must contain timestamp and consumption_kw columns.")

    raw_history["timestamp"] = pd.to_datetime(raw_history["timestamp"], errors="coerce")
    raw_history["consumption_kw"] = pd.to_numeric(
        raw_history["consumption_kw"], errors="coerce"
    )
    raw_history = raw_history.dropna(subset=["timestamp", "consumption_kw"])
    raw_history = raw_history[
        np.isfinite(raw_history["consumption_kw"].to_numpy(dtype=float))
    ]
    raw_history = raw_history.sort_values("timestamp").drop_duplicates(
        "timestamp", keep="last"
    )
    history = raw_history.set_index("timestamp")["consumption_kw"].astype(float)
    history.index.name = "timestamp"

    if len(history) < 168 or not history.index.is_monotonic_increasing:
        raise RuntimeError("Hourly history is empty, too short, or not chronological.")

    predictions = pd.read_csv(PREDICTIONS_PATH)
    expected_prediction_columns = {"timestamp", "actual_kw", "predicted_kw"}
    if not expected_prediction_columns.issubset(predictions.columns):
        raise RuntimeError("Held-out predictions file has an invalid schema.")
    predictions["timestamp"] = pd.to_datetime(predictions["timestamp"], errors="coerce")
    for column in ("actual_kw", "predicted_kw"):
        predictions[column] = pd.to_numeric(predictions[column], errors="coerce")
    predictions = predictions.dropna(
        subset=["timestamp", "actual_kw", "predicted_kw"]
    ).tail(5_000)

    if predictions.empty:
        raise RuntimeError("Held-out prediction history is empty or invalid.")

    _limit_estimator_parallelism(bundle["estimator"])
    return bundle, metrics_data, history, predictions


# Startup failures are explicit in Render logs rather than surfacing later as
# repeated, opaque 500 responses from individual endpoints.
model_bundle, metrics, HISTORY, TEST_PREDICTIONS = _load_runtime_artifacts()
FEATURE_COLUMNS = list(model_bundle["features"])

app = Flask(
    __name__,
    static_folder=str(ROOT / "web"),
    static_url_path="",
)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
app.config["JSON_SORT_KEYS"] = False


def series() -> pd.Series:
    """Return an isolated working copy; callers cannot mutate shared history."""
    return HISTORY.copy()


def _json_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert the small chart sample to plain JSON-safe Python values."""
    records: list[dict[str, Any]] = []
    for row in frame.to_dict(orient="records"):
        records.append(
            {
                "timestamp": pd.Timestamp(row["timestamp"]).isoformat(),
                "actual_kw": float(row["actual_kw"]),
                "predicted_kw": float(row["predicted_kw"]),
            }
        )
    return records


@app.get("/")
def home():
    return send_from_directory(str(ROOT / "web"), "index.html")


@app.get("/api/health")
def health():
    return jsonify(
        status="ok",
        model=model_bundle.get("model_name", "unknown"),
        version=model_bundle.get("version", "unknown"),
        observations=int(len(HISTORY)),
    )


@app.get("/api/summary")
def summary():
    current = HISTORY
    selected = metrics.get("selected", model_bundle.get("model_name"))
    predictions = TEST_PREDICTIONS.tail(96).copy()

    return jsonify(
        unit="kW",
        observations=int(len(current)),
        start=current.index.min().isoformat(),
        end=current.index.max().isoformat(),
        average=round(float(current.mean()), 3),
        peak=round(float(current.max()), 3),
        latest=round(float(current.iloc[-1]), 3),
        selected=selected,
        metrics=metrics["metrics"],
        history=current.tail(168).round(3).tolist(),
        predictions=_json_records(predictions),
    )


@app.post("/api/forecast")
def forecast():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="Request body must be a JSON object."), 400

    horizon = body.get("horizon", 24)
    # type(...) is int deliberately rejects True / False, which Python otherwise
    # treats as integers (True == 1).
    if type(horizon) is not int or horizon not in ALLOWED_HORIZONS:
        return jsonify(error="horizon must be one of 1, 6, 24, or 168 hours."), 400

    working = series()
    forecast_values: list[float] = []
    forecast_times: list[str] = []

    for _ in range(horizon):
        timestamp = working.index[-1] + pd.Timedelta(hours=1)
        feature_frame = features(pd.DatetimeIndex([timestamp]), working)
        missing = [name for name in FEATURE_COLUMNS if name not in feature_frame.columns]
        if missing:
            logger.error("Saved model expects unavailable feature(s): %s", missing)
            return jsonify(error="The saved model feature configuration is invalid."), 500

        row = feature_frame.loc[:, FEATURE_COLUMNS]
        if row.isna().any().any():
            return jsonify(error="Insufficient lag history to generate this forecast."), 422

        try:
            with MODEL_LOCK:
                value = float(model_bundle["estimator"].predict(row)[0])
        except Exception:
            logger.exception("Model inference failed at forecast step %s.", len(forecast_values) + 1)
            return jsonify(error="The forecasting model could not complete this request."), 500

        if not np.isfinite(value):
            logger.error("Model returned a non-finite prediction at %s.", timestamp)
            return jsonify(error="The model returned an invalid prediction."), 500

        value = max(0.0, value)
        working.loc[timestamp] = value
        forecast_values.append(round(value, 3))
        forecast_times.append(timestamp.isoformat())

    return jsonify(
        model=model_bundle.get("model_name", "unknown"),
        unit="kW average demand",
        horizon_hours=horizon,
        forecast=[
            {"timestamp": timestamp, "predicted_kw": value}
            for timestamp, value in zip(forecast_times, forecast_values)
        ],
        note=(
            "Recursive forecast: each predicted hour becomes lag history for "
            "the next step; no future actuals are used."
        ),
    )


@app.post("/api/upload")
def upload():
    uploaded = request.files.get("file")
    if uploaded is None or not uploaded.filename:
        return jsonify(error="Please choose a CSV file."), 400
    if not uploaded.filename.lower().endswith(".csv"):
        return jsonify(error="Only .csv files are accepted."), 400

    try:
        # Read at most one row beyond the limit, so a huge row-count file cannot
        # be fully materialized in memory even when its byte size is compressed.
        data = pd.read_csv(uploaded, nrows=MAX_UPLOAD_ROWS + 1)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError, ValueError) as exc:
        logger.info("CSV upload rejected during parsing: %s", exc)
        return jsonify(error="The uploaded file is not a readable CSV."), 400

    if len(data) > MAX_UPLOAD_ROWS:
        return jsonify(error=f"CSV files are limited to {MAX_UPLOAD_ROWS:,} rows."), 413

    columns = {str(column).strip().casefold(): column for column in data.columns}
    timestamp_column = next(
        (columns[key] for key in ("timestamp", "datetime", "date") if key in columns),
        None,
    )
    value_column = next(
        (
            columns[key]
            for key in (
                "consumption_kw",
                "energy",
                "consumption",
                "global_active_power",
            )
            if key in columns
        ),
        None,
    )
    if timestamp_column is None or value_column is None:
        return jsonify(
            error=(
                "CSV needs a timestamp/date column and an "
                "energy/consumption column."
            )
        ), 400

    received = int(len(data))
    parsed = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(
                data[timestamp_column], errors="coerce", utc=True
            ),
            "value": pd.to_numeric(data[value_column], errors="coerce"),
        }
    )
    numeric_values = parsed["value"].to_numpy(dtype=float, na_value=np.nan)
    valid_mask = (
        parsed["timestamp"].notna().to_numpy()
        & np.isfinite(numeric_values)
        & (numeric_values >= 0)
    )
    parsed = parsed.loc[valid_mask].sort_values("timestamp")
    parsed = parsed.drop_duplicates("timestamp", keep="last")

    valid_rows = int(len(parsed))
    if valid_rows < MIN_VALID_UPLOAD_ROWS:
        return jsonify(
            error=f"At least {MIN_VALID_UPLOAD_ROWS} valid, unique observations are required.",
            rows_received=received,
            valid_rows=valid_rows,
        ), 400

    preview = [
        {
            "timestamp": timestamp.isoformat(),
            "consumption_kw": round(float(value), 6),
        }
        for timestamp, value in parsed.head(8)[["timestamp", "value"]].itertuples(
            index=False, name=None
        )
    ]

    return jsonify(
        rows_received=received,
        valid_rows=valid_rows,
        duplicates_or_invalid=received - valid_rows,
        first=parsed["timestamp"].iloc[0].isoformat(),
        last=parsed["timestamp"].iloc[-1].isoformat(),
        preview=preview,
        note=(
            "Validated preview only; uploads are not persisted or used to "
            "retrain the packaged model."
        ),
    )


@app.errorhandler(HTTPException)
def handle_http_error(error: HTTPException):
    if request.path.startswith("/api/"):
        return jsonify(error=error.description), error.code
    return error


@app.errorhandler(Exception)
def handle_unexpected_error(error: Exception):
    logger.exception(
        "Unhandled request failure: %s %s",
        request.method,
        request.path,
    )
    if request.path.startswith("/api/"):
        return jsonify(error="Unexpected server error. Please retry."), 500
    return "Unexpected server error.", 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
