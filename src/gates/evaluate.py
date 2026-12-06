"""Matching of alerts to faults, metrics, and budget calibration."""
from __future__ import annotations

import numpy as np

from gates.faults import Fault
from gates.gating import apply_gates, raw_signals

TOLERANCE = 2   # an alert counts for fault [s, e] if it falls in [s, e + TOLERANCE]


def match(alerts: np.ndarray, faults: list[Fault], lo: int, hi: int) -> dict:
    """Score emitted alerts in [lo, hi] against faults. Returns counts for pooling.
    `detected` is the primary (direction-agnostic) rule of the analysis plan. `detected_dir` is a post-hoc
    sensitivity rule: only alerts whose sign equals the fault's direction count."""
    days = np.flatnonzero(alerts[lo:hi + 1]) + lo
    covered = np.zeros(len(alerts), bool)
    detected, detected_dir, delays = [], [], []
    for f in faults:
        win_hi = min(f.end + TOLERANCE, hi)
        covered[f.start:win_hi + 1] = True
        hit = days[(days >= f.start) & (days <= win_hi)]
        detected.append(hit.size > 0)
        detected_dir.append(bool((alerts[hit] == f.direction).any()))
        delays.append(int(hit[0] - f.start) if hit.size else None)
    false = int((~covered[days]).sum()) if days.size else 0
    return {"n_alerts": int(days.size), "n_false": false, "detected": detected,
            "detected_dir": detected_dir, "delays": delays}


def false_rate_per_100(score_list, lam_list, mask, k, gates, lo, hi) -> float:
    """Pooled false alerts per 100 monitor-days on a clean period [lo, hi] across series."""
    n_alerts, days = 0, 0
    for score, lam in zip(score_list, lam_list):
        a = apply_gates(raw_signals(score, k, mask), lam, gates)
        n_alerts += int(np.count_nonzero(a[lo:hi + 1]))
        days += int((~mask[lo:hi + 1]).sum())
    return 100.0 * n_alerts / days


def k_grid(score_list, lo, hi, n: int = 60) -> np.ndarray:
    """Candidate thresholds: quantiles of |score| on the calibration period, from the 50th to near the max.
    Threshold-dependent detectors supply their own grid."""
    if hasattr(score_list[0], "grid"):
        return score_list[0].grid()
    a = np.abs(np.concatenate([s[lo:hi + 1] for s in score_list]))
    a = a[a > 0]
    if a.size == 0:
        return np.array([1.0])
    q = np.unique(np.quantile(a, 1 - np.geomspace(0.5, 1e-5, n)))
    return q


def calibrate(score_list, lam_list, mask, gates, lo, hi, budget) -> tuple[float, float, bool]:
    """Smallest k on the grid whose pooled clean false-alert rate <= budget. Returns (k, achieved rate, feasible)."""
    for k in k_grid(score_list, lo, hi):
        r = false_rate_per_100(score_list, lam_list, mask, k, gates, lo, hi)
        if r <= budget:
            return float(k), r, True
    k = float(k_grid(score_list, lo, hi)[-1]) + 1e-9
    return k, false_rate_per_100(score_list, lam_list, mask, k, gates, lo, hi), False
