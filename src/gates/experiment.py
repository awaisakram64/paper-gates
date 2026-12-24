"""M4 pipeline steps, written as per-series functions so they can run in parallel processes.

Pass 1  clean_pass:       fit SARIMA on warm-up, clean scores and lambda for every detector.
Pass 2  calibration_pass: per series, alert counts on the clean calibration period for every
                          detector x configuration x grid threshold (summed across series later).
Pass 3  test_pass:        per series and seed, plant faults, rescore, apply the calibrated
                          thresholds and gates, and record per-fault and per-cell outcomes.
"""

from __future__ import annotations

import warnings

import numpy as np

from gates.detectors import DETECTORS, CusumScore, all_scores
from gates.evaluate import match
from gates.faults import apply_faults, place_faults
from gates.gating import CONFIGS, apply_gates, raw_signals
from gates.series import CALIB, WARMUP, WINDOW

CAL_LO, CAL_HI = WARMUP, WARMUP + CALIB - 1
TEST_LO, TEST_HI = WARMUP + CALIB, WINDOW - 1
SEEDS = tuple(range(10))
MAGNITUDE = {"low_main": 3.0, "high_main": 0.25}


def _sarima_from_params(x_warm: np.ndarray, params: np.ndarray, sd: float):
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = SARIMAX(
            x_warm.astype(float),
            order=(1, 1, 1),
            seasonal_order=(1, 1, 1, 7),
            enforce_stationarity=False,
            enforce_invertibility=False,
        ).filter(params)
    return res, sd


def clean_pass(task):
    """task = (x, dow). Returns SARIMA params and sd, plus clean scores (arrays) and lambda."""
    from gates.detectors import fit_sarima

    x, dow = task
    res, sd = fit_sarima(x[:WARMUP])
    scores, lam = all_scores(x, dow, (res, sd))
    arrays = {k: v for k, v in scores.items() if isinstance(v, np.ndarray)}
    return {"params": np.asarray(res.params), "sd": sd, "scores": arrays, "lam": lam}


def _scores_with_cusum(x, clean):
    s = dict(clean["scores"])
    s["cusum"] = CusumScore(x, clean["lam"])
    return s


def calibration_pass(task):
    """task = (x, clean, mask, grids). Returns counts[det][config] = array of alert counts per grid k
    on the calibration period, and the number of unmasked calibration days."""
    x, clean, mask, grids = task
    scores = _scores_with_cusum(x, clean)
    lam = clean["lam"]
    out = {}
    for det in DETECTORS:
        sigs = [raw_signals(scores[det], k, mask) for k in grids[det]]
        out[det] = {
            cfg: np.array(
                [
                    np.count_nonzero(apply_gates(s, lam, g)[CAL_LO : CAL_HI + 1])
                    for s in sigs
                ]
            )
            for cfg, g in CONFIGS.items()
        }
    return out, int((~mask[CAL_LO : CAL_HI + 1]).sum())


def frontier_pass(task):
    """task = (series_index, x, clean, dow, mask, grids, arm). grids[det] = thresholds to sweep.
    Returns sums[(det, cfg)] = array (len(grid), 4) of [detected, detected_dir, n_faults, n_false]
    over all seeds; fault placement and values are identical to test_pass."""
    i, x, clean, dow, mask, grids, arm = task
    sarima = _sarima_from_params(x[:WARMUP], clean["params"], clean["sd"])
    m = MAGNITUDE[arm]
    sums = {
        (d, cfg): np.zeros((len(grids[d]), 4), np.int64)
        for d in DETECTORS
        for cfg in CONFIGS
    }
    for seed in SEEDS:
        rng = np.random.default_rng([seed, i, int(m * 1000), 4])
        faults = place_faults(TEST_LO, TEST_HI, mask, m, rng)
        y = apply_faults(x, clean["lam"], faults, rng)
        scores, lam = all_scores(y, dow, sarima)
        for det in DETECTORS:
            for j, k in enumerate(grids[det]):
                sig = raw_signals(scores[det], k, mask)
                for cfg, g in CONFIGS.items():
                    r = match(apply_gates(sig, lam, g), faults, TEST_LO, TEST_HI)
                    sums[(det, cfg)][j] += (
                        sum(r["detected"]),
                        sum(r["detected_dir"]),
                        len(faults),
                        r["n_false"],
                    )
    return sums, int((~mask[TEST_LO : TEST_HI + 1]).sum()) * len(SEEDS)


def test_pass(task):
    """task = (series_index, x, clean, dow, mask, ks, arm).
    ks[(det, cfg, budget)] = calibrated threshold. Returns (fault_rows, cell_rows)."""
    i, x, clean, dow, mask, ks, arm = task
    sarima = _sarima_from_params(x[:WARMUP], clean["params"], clean["sd"])
    m = MAGNITUDE[arm]
    fault_rows, cell_rows = [], []
    test_days = int((~mask[TEST_LO : TEST_HI + 1]).sum())
    for seed in SEEDS:
        rng = np.random.default_rng([seed, i, int(m * 1000), 4])
        faults = place_faults(TEST_LO, TEST_HI, mask, m, rng)
        y = apply_faults(x, clean["lam"], faults, rng)
        scores, lam = all_scores(y, dow, sarima)
        sig_cache = {}
        for (det, cfg, budget), k in ks.items():
            key = (det, k)
            if key not in sig_cache:
                sig_cache[key] = raw_signals(scores[det], k, mask)
            a = apply_gates(sig_cache[key], lam, CONFIGS[cfg])
            r = match(a, faults, TEST_LO, TEST_HI)
            cell_rows.append(
                (arm, i, seed, det, cfg, budget, r["n_alerts"], r["n_false"], test_days)
            )
            for order, f in enumerate(faults):
                hit, hit_dir, d = (
                    r["detected"][order],
                    r["detected_dir"][order],
                    r["delays"][order],
                )
                fault_rows.append(
                    (
                        arm,
                        i,
                        seed,
                        det,
                        cfg,
                        budget,
                        f.kind,
                        f.end - f.start + 1,
                        f.direction,
                        bool(hit),
                        hit_dir,
                        -1 if d is None else d,
                        order,
                        r["window_alerts"][order],
                    )
                )
    return fault_rows, cell_rows
