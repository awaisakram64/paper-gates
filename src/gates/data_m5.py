"""Load the public M5 (Walmart) daily unit-sales data and build analysis series.

Source: Zenodo record 12636070 (re-upload of the Kaggle M5 Forecasting Accuracy data).
Two series families are built:
- item-store series (30,490): mostly intermittent and low-count;
- store-department aggregates (70): high-volume.
"""
from __future__ import annotations

import hashlib
import os
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(os.environ.get("GATES_DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
RAW_ZIP = DATA / "raw" / "m5" / "m5-forecasting-accuracy.zip"
EXPECTED_SHA256 = "0349ba38a2efd30d0f5acc6394c1110e140e1a990c650d7b5ca44c5b25dd12f5"


def verify_archive(path: Path) -> None:
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(f"M5 SHA-256 mismatch for {path}: {digest}")


def _read(name: str) -> pd.DataFrame:
    with zipfile.ZipFile(RAW_ZIP) as z, z.open(name) as f:
        return pd.read_csv(f)


def load_item_store() -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    """Return (sales, dates). `sales` has one row per item-store and one column per day."""
    verify_archive(RAW_ZIP)
    sales = _read("sales_train_evaluation.csv")
    cal = _read("calendar.csv")
    day_cols = [c for c in sales.columns if c.startswith("d_")]
    dates = pd.DatetimeIndex(cal.set_index("d").loc[day_cols, "date"].pipe(pd.to_datetime))
    meta = sales[["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"]]
    values = sales[day_cols].to_numpy(dtype=np.int32)
    return pd.concat([meta, pd.DataFrame(values, columns=dates)], axis=1), dates


def store_dept_aggregates(sales: pd.DataFrame, dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Sum item-store series to store x department (70 high-volume series)."""
    agg = sales.groupby(["store_id", "dept_id"])[list(dates)].sum()
    agg.index = [f"{s}_{d}" for s, d in agg.index]
    return agg
