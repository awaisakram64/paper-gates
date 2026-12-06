"""Per-series descriptive statistics used to select usable segments."""
from __future__ import annotations

import numpy as np
import pandas as pd


def profile_series(values: np.ndarray) -> dict:
    """Statistics for one daily series, computed after its first nonzero day.

    weekly_strength: share of variance (of the series divided by its centred
    28-day rolling mean) explained by day-of-week means. 0 = no weekly pattern.
    """
    nz = np.flatnonzero(values)
    if nz.size == 0:
        return {"active_days": 0}
    v = values[nz[0]:].astype(float)
    n = v.size
    mean = v.mean()
    zero_frac = float((v == 0).mean())
    nonzero = v[v > 0]
    adi = n / max(nonzero.size, 1)                       # average demand interval
    cv2 = float((nonzero.std() / nonzero.mean()) ** 2) if nonzero.size > 1 else np.nan
    level = pd.Series(v).rolling(28, center=True, min_periods=14).mean().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(level > 0, v / level, np.nan)
    ok = np.isfinite(ratio)
    weekly_strength = np.nan
    if ok.sum() > 56:
        r = ratio[ok]
        dow = np.arange(n)[ok] % 7
        dow_means = np.array([r[dow == k].mean() for k in range(7)])
        total_var = r.var()
        weekly_strength = float(dow_means[dow].var() / total_var) if total_var > 0 else np.nan
    return {
        "active_days": n,
        "mean": float(mean),
        "median": float(np.median(v)),
        "p95": float(np.percentile(v, 95)),
        "zero_frac": zero_frac,
        "adi": float(adi),
        "cv2": cv2,
        "weekly_strength": weekly_strength,
    }


def regime(row: pd.Series) -> str:
    """Count regime by mean daily value after first sale."""
    m = row["mean"]
    if not np.isfinite(m) or row["active_days"] == 0:
        return "inactive"
    if m < 0.5:
        return "very_sparse"
    if m <= 5:
        return "low_count"
    if m <= 50:
        return "medium"
    return "high_volume"
