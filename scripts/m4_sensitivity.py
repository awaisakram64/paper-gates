"""Post-hoc check of the 60-quantile design against 600 quantiles at B=3.

Run with the paper's environment and M5 file. No original outputs are changed.
"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from m4_analyze import h1_rules

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "results" / "sensitivity"

sys.path.insert(0, str(ROOT / "src"))
from gates.series import build_arms
from gates.detectors import expected, score_poisson, score_c_chart, score_rolling_z
from gates.evaluate import k_grid, match
from gates.gating import CONFIGS, COOLDOWN, raw_signals, apply_gates
from gates.experiment import CAL_LO, CAL_HI, TEST_LO, TEST_HI, MAGNITUDE, SEEDS
from gates.faults import place_faults, apply_faults

DETS = dict(poisson=score_poisson, c_chart=score_c_chart, rolling_z=score_rolling_z)


def score(x, dow):
    e = expected(x, dow)
    return e["lam"], {d: np.nan_to_num(fn(x, e)) for d, fn in DETS.items()}


def thresholds(scores, mask, n, store_weights=None, selected=None):
    grid = k_grid(scores, CAL_LO, CAL_HI, n=n)
    days = len(scores) * (~mask[CAL_LO : CAL_HI + 1]).sum()
    last = np.full((len(scores), len(grid)), -1000, dtype=int)
    counts = np.zeros((2, len(scores), len(grid)), dtype=np.int32)
    for t, x in enumerate(np.abs(np.asarray(scores)).T[: CAL_HI + 1]):
        if mask[t]:
            continue
        raw = x[:, None] >= grid
        fire = raw & (last < t - COOLDOWN)
        last[fire] = t
        if t >= CAL_LO:
            counts[0] += raw
            counts[1] += fire
    for cfg, by_series in zip(("none", "G4"), counts):
        rates = by_series.sum(axis=0) * 100 / days
        if n == 60 and store_weights is not None:
            # Preserve the original candidate grid. Re-pool calibration days
            # and choose a new threshold separately within each store draw.
            possible = 100 * (store_weights @ by_series) <= 3 * store_weights.sum(
                axis=1, keepdims=True
            ) * (days // len(scores))
            if not possible.any(axis=1).all():
                raise ValueError("infeasible store replicate")
            selected[cfg] = grid[possible.argmax(axis=1)]
        i = np.flatnonzero(rates <= 3)[0]
        yield cfg, grid[i], rates[i]


def store_draws(ids):
    stores = [re.search(r"(?:^|_)((?:CA|TX|WI)_\d)(?:_|$)", s).group(1) for s in ids]
    labels, inv = np.unique(stores, return_inverse=True)
    n = len(labels)
    counts = np.random.default_rng(20261224).multinomial(
        n, np.full(n, 1 / n), size=2000
    )
    return n, counts[:, inv]


def main():
    HERE.mkdir(exist_ok=True, parents=True)
    cluster_rows = []
    arms = build_arms()
    rows = []
    injections = []
    for name, m in MAGNITUDE.items():
        arm = arms[name]
        dow, mask = arm.dates.dayofweek.to_numpy(), arm.mask
        clean = [score(x, dow) for x in arm.values]
        nstores, weights = store_draws(arm.ids)
        choices = {d: {} for d in DETS}
        settings = {
            (d, n, cfg): (k, rate)
            for d in DETS
            for n in (60, 600)
            for cfg, k, rate in thresholds(
                [s[d] for _, s in clean], mask, n, weights, choices[d]
            )
        }
        # Score each distinct selected threshold once per seed and series.
        lookup = {
            (d, cfg, k): np.zeros(len(clean))
            for d in DETS
            for cfg, ks in choices[d].items()
            for k in np.unique(ks)
        }
        totals = {key: np.zeros((len(clean), 2)) for key in settings}
        unchanged = faults_n = 0
        for i, x in enumerate(arm.values):
            for seed in SEEDS:
                rng = np.random.default_rng([seed, i, int(m * 1000), 4])
                faults = place_faults(TEST_LO, TEST_HI, mask, m, rng)
                y = apply_faults(x, clean[i][0], faults, rng)
                for order, f in enumerate(faults):
                    sl = slice(f.start, f.end + 1)
                    same = np.array_equal(x[sl], y[sl])
                    injections.append(
                        (
                            name,
                            i,
                            seed,
                            order,
                            f.kind,
                            f.end - f.start + 1,
                            same,
                            arm.ids[i],
                            arm.dates[f.start].date(),
                            arm.dates[f.end].date(),
                            int(x[sl].sum()),
                            int(y[sl].sum()),
                        )
                    )
                    unchanged += same
                    faults_n += 1
                lam, sc = score(y, dow)
                for (d, cfg, k), v in lookup.items():
                    a = apply_gates(raw_signals(sc[d], k, mask), lam, CONFIGS[cfg])
                    hits = match(a, faults, TEST_LO, TEST_HI)["detected"]
                    v[i] += np.mean(hits) / len(SEEDS)
                for key, (k, _) in settings.items():
                    d, n, cfg = key
                    a = apply_gates(raw_signals(sc[d], k, mask), lam, CONFIGS[cfg])
                    r = match(a, faults, TEST_LO, TEST_HI)
                    totals[key][i] += np.array(
                        [sum(r["detected"]), sum(r["detected_dir"])]
                    ) / (len(faults) * len(SEEDS))
        for d in DETS:
            means = {}
            for cfg, ks in choices[d].items():
                means[cfg] = np.empty(len(ks))
                for k in np.unique(ks):
                    w = weights[ks == k]
                    means[cfg][ks == k] = (w @ lookup[d, cfg, k]) / w.sum(axis=1)
            lo, mid, hi = np.percentile(
                100 * (means["G4"] - means["none"]), [2.5, 50, 97.5]
            )
            cluster_rows.append(
                dict(
                    arm=name,
                    detector=d,
                    stores=nstores,
                    lo_pp=lo,
                    median_pp=mid,
                    hi_pp=hi,
                )
            )
        print(name, unchanged, "unchanged of", faults_n, flush=True)
        for key, (k, rate) in settings.items():
            d, n, cfg = key
            v = totals[key]
            diff = v - totals[d, n, "none"]
            idx = np.random.default_rng(20261207).integers(
                0, len(v), size=(2000, len(v))
            )
            lo, hi = np.percentile(100 * diff[idx].mean(axis=1), [2.5, 97.5], axis=0)
            rows.append(
                dict(
                    arm=name,
                    detector=d,
                    quantiles=n,
                    config=cfg,
                    k=k,
                    clean_rate=rate,
                    recall=v[:, 0].mean(),
                    recall_dir=v[:, 1].mean(),
                    lo_pp=lo[0],
                    hi_pp=hi[0],
                    dir_lo_pp=lo[1],
                    dir_hi_pp=hi[1],
                    gain_pp=100 * diff[:, 0].mean(),
                    gain_dir_pp=100 * diff[:, 1].mean(),
                )
            )
    pd.DataFrame(cluster_rows).to_csv(HERE / "store_bootstrap.csv", index=False)
    result = pd.DataFrame(rows)
    keys = ["arm", "detector", "config"]
    ref = ROOT / "results" / "m4"
    for file, col in [
        ("recall_gains", "recall"),
        ("recall_gains_direction_aware", "recall_dir"),
        ("calibration", "clean_rate"),
    ]:
        original = pd.read_csv(ref / (file + ".csv")).query("budget == 3")
        merged = result.query("quantiles == 60").merge(
            original, on=keys, suffixes=("", "_ref"), validate="1:1"
        )
        assert len(merged) == 12
        target = "clean_rate_per_100" if col == "clean_rate" else "recall_ref"
        np.testing.assert_allclose(merged[col], merged[target], rtol=0, atol=1e-12)
    result.to_csv(HERE / "grid_sensitivity.csv", index=False)
    print(result.round(5).to_string(index=False))
    inject = pd.DataFrame(
        injections,
        columns=[
            "arm",
            "series",
            "seed",
            "order",
            "kind",
            "duration",
            "same",
            "series_id",
            "start",
            "end",
            "original_total",
            "injected_total",
        ],
    )
    inject.to_csv(HERE / "injections.csv", index=False)
    inject.groupby(["arm", "kind", "duration"]).same.agg(
        ["size", "sum", "mean"]
    ).to_csv(HERE / "unchanged.csv")
    f = pd.read_parquet(
        ref / "faults.parquet", filters=[("budget", "=", 3), ("arm", "=", "low_main")]
    )
    keys = ["arm", "series", "seed"]
    assert not f.duplicated(keys + ["detector", "config", "order"]).any()
    f = f.merge(
        inject, on=keys + ["order", "kind", "duration"], how="left", validate="m:1"
    )
    assert not f.same.isna().any()
    down = f.query("direction == -1 and config == 'none'")
    recall = pd.DataFrame(
        {
            label: sample.groupby(["detector", "series"])
            .detected_dir.mean()
            .groupby(level=0)
            .mean()
            for label, sample in [("all", down), ("changed", down[~down.same])]
        }
    )
    print(recall)
    recall.to_csv(HERE / "downward_recall.csv")
    shifts = f.query("config == 'G2' and kind == 'shift_up' and detected")
    (shifts.delay >= shifts.duration).groupby(shifts.detector).agg(
        ["size", "sum", "mean"]
    ).to_csv(HERE / "recovery.csv")
    # Direct time vs value differences and two interpretations of the H1 rule.
    both = pd.read_parquet(
        ref / "faults.parquet",
        filters=[("budget", "=", 3), ("config", "in", ["none", "time", "value"])],
    )
    contrasts = []
    for (arm, det), g in both.groupby(["arm", "detector"]):
        for rule in ("detected", "detected_dir"):
            w = g.groupby(["series", "config"])[rule].mean().unstack()
            t, v = (w.time - w.none).mean(), (w.value - w.none).mean()
            diff = (w.time - w.value).to_numpy()
            idx = np.random.default_rng(20261207).integers(
                0, len(w), size=(2000, len(w))
            )
            lo, hi = np.percentile(100 * diff[idx].mean(axis=1), [2.5, 97.5])
            original, positive = h1_rules(t, v)
            contrasts.append(
                dict(
                    arm=arm,
                    detector=det,
                    rule=rule,
                    time_pp=100 * t,
                    value_pp=100 * v,
                    original=original,
                    with_positive=positive,
                    direct_pp=100 * diff.mean(),
                    lo_pp=lo,
                    hi_pp=hi,
                )
            )
    pd.DataFrame(contrasts).to_csv(HERE / "time_vs_value.csv", index=False)


if __name__ == "__main__":
    main()
