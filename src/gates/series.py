"""Build the experiment arms from M5: seeded series selection and fixed windows.

Window per series: the last 1,095 days, split into
  warm-up      days    0..364  (history for trailing estimates; never scored)
  calibration  days  365..729  (clean; used to set the alert threshold k)
  test         days  730..1094 (planted faults; reported results)
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from gates.data_m5 import load_item_store, store_dept_aggregates
from gates.profile import profile_series, regime

WARMUP, CALIB, TEST = 365, 365, 365
WINDOW = WARMUP + CALIB + TEST
MAIN_SEED, PILOT_SEED = 20261205, 20261206
N_LOW_MAIN, N_PILOT = 200, 10


@dataclass
class Arm:
    name: str
    ids: list[str]
    values: np.ndarray          # (n_series, WINDOW) int
    dates: pd.DatetimeIndex     # WINDOW dates

    @property
    def mask(self) -> np.ndarray:
        """True on days excluded from fault placement and scoring (24 to 26 December)."""
        return np.asarray((self.dates.month == 12) & (self.dates.day >= 24) & (self.dates.day <= 26))


def _stratified(df: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    shares = df.cat_id.value_counts(normalize=True).sort_index()
    take = (shares * n).round().astype(int)
    take.iloc[-1] += n - take.sum()
    parts = [g.iloc[rng.permutation(len(g))[: take[c]]] for c, g in df.groupby("cat_id")]
    return pd.concat(parts)


def build_arms() -> dict[str, Arm]:
    """Return arms: low_main, low_pilot, high_main, high_pilot. Deterministic."""
    sales, dates = load_item_store()
    vals = sales[list(dates)].to_numpy()
    w = dates[-WINDOW:]

    prof = pd.DataFrame([profile_series(v) for v in vals])
    prof["regime"] = prof.apply(regime, axis=1)
    prof["id"], prof["cat_id"] = sales["id"].to_numpy(), sales["cat_id"].to_numpy()
    win = vals[:, -WINDOW:]
    year_means = np.stack([win[:, i * 365:(i + 1) * 365].mean(axis=1) for i in range(3)], axis=1)
    prof["window_mean"] = win.mean(axis=1)
    prof["min_year_mean"] = year_means.min(axis=1)
    # Low-count is defined on the analysis window itself: mean 0.5-5/day, and every year averages >= 0.25/day
    pool = prof[(prof.window_mean >= 0.5) & (prof.window_mean <= 5) & (prof.min_year_mean >= 0.25)]

    low_main = _stratified(pool, N_LOW_MAIN, MAIN_SEED)
    low_pilot = _stratified(pool.drop(low_main.index), N_PILOT, PILOT_SEED)

    agg = store_dept_aggregates(sales, dates)
    hp = pd.DataFrame([profile_series(v) for v in agg.to_numpy()], index=agg.index)
    high_ids = list(hp.index[hp["mean"] > 50])
    rng = np.random.default_rng(PILOT_SEED)
    pilot_hi = sorted(rng.choice(high_ids, N_PILOT, replace=False))
    main_hi = [i for i in high_ids if i not in pilot_hi]

    def arm(name, ids, matrix):
        return Arm(name, list(ids), matrix[:, -WINDOW:].astype(np.int64), w)

    item_vals = pd.DataFrame(vals, index=sales["id"])
    return {
        "low_main": arm("low_main", low_main["id"], item_vals.loc[low_main["id"]].to_numpy()),
        "low_pilot": arm("low_pilot", low_pilot["id"], item_vals.loc[low_pilot["id"]].to_numpy()),
        "high_main": arm("high_main", main_hi, agg.loc[main_hi].to_numpy()),
        "high_pilot": arm("high_pilot", pilot_hi, agg.loc[pilot_hi].to_numpy()),
    }
