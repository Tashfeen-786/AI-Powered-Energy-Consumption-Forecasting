"""Shared, deterministic feature construction for training and inference."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def features(index: pd.DatetimeIndex, series: pd.Series) -> pd.DataFrame:
    """Build calendar and strictly historical lag features for the given times."""
    index = pd.DatetimeIndex(index)
    frame = pd.DataFrame(index=index)
    frame["hour"] = index.hour
    frame["dow"] = index.dayofweek
    frame["month"] = index.month
    frame["doy"] = index.dayofyear

    for column, period in (("hour", 24), ("dow", 7), ("month", 12)):
        frame[f"{column}_sin"] = np.sin(2 * np.pi * frame[column] / period)
        frame[f"{column}_cos"] = np.cos(2 * np.pi * frame[column] / period)

    for lag in (1, 24, 168):
        lagged_index = index - pd.Timedelta(hours=lag)
        frame[f"lag_{lag}"] = series.reindex(lagged_index).to_numpy()

    return frame
