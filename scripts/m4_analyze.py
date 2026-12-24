"""M4 analysis under analysis plan v1.0. Reads results/m4/*.parquet and writes results/m4/summary.md + tables.

Statistics: per-series recall (mean over seeds and faults), bootstrap over series (2,000 resamples,
seed 20261207), paired differences against 'none', Holm correction over the 11 contrasts per arm x detector.

Clarification of K2 applied here (stated before reading results): H1 is supported for an arm x detector
only if the time-based gain is positive AND at least 2x the value-based gain.

Post-hoc additions (added after reading the first results, labelled as such in the summary):
- direction-aware matching as a sensitivity analysis (column `detected_dir`);
- test-period false-alert rate, to check that the calibrated budget holds out of sample.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
IN = ROOT / "results" / "m4"
RNG_SEED, N_BOOT = 20261207, 2000
SINGLE = ["G1", "G2", "G3", "G4"]
CONTRASTS = [
    "G1",
    "G2",
    "G3",
    "G4",
    "all",
    "all-G1",
    "all-G2",
    "all-G3",
    "all-G4",
    "value",
    "time",
]
DETS = ["rolling_z", "sarima", "poisson", "negbin", "c_chart", "cusum"]
SINGLE_DAY = [d for d in DETS if d != "cusum"]
DOWN = ["drop", "shift_down", "outage"]


def boot(v: np.ndarray) -> tuple[float, float, float, float]:
    """Mean, 95% CI and two-sided bootstrap p-value (for difference from 0) over series."""
    v = np.asarray(v, float)
    rng = np.random.default_rng(RNG_SEED)
    idx = rng.integers(0, len(v), (N_BOOT, len(v)))
    means = v[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    p = min(1.0, 2 * min((means <= 0).mean(), (means >= 0).mean()))
    return float(v.mean()), float(lo), float(hi), float(p)


N_FLIPS = 49_999


def sign_flip_p(diff, draws=N_FLIPS):
    """Two-sided test under independent sign symmetry of the paired series differences.

    Group equal magnitudes for speed. The number of positive signs in each
    group is binomial. Count ties, including the observed arrangement once.
    """
    v = np.asarray(diff, dtype=float)
    if v.ndim != 1 or not len(v) or not np.isfinite(v).all() or draws < 1:
        raise ValueError("invalid paired sample or simulation count")
    mag, n = np.unique(np.round(np.abs(v[v != 0]), 12), return_counts=True)
    if not len(n):
        return 1.0
    rng = np.random.default_rng(RNG_SEED)
    sums = (2 * rng.binomial(n, 0.5, (draws, len(n))) - n) @ mag
    extreme = np.count_nonzero(np.abs(sums) >= abs(v.sum()) - 1e-10)
    return float((1 + extreme) / (1 + draws))


def h1_rules(time_gain, value_gain):
    original = time_gain >= 2 * value_gain
    return original, original and time_gain > 0


def holm(ps: list[float]) -> list[float]:
    order = np.argsort(ps)
    adj, running = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = running
    return adj


def per_series(
    f: pd.DataFrame, extra: list[str] | None = None, col: str = "detected"
) -> pd.Series:
    keys = ["arm", "detector", "config", "budget"] + (extra or []) + ["series"]
    return f.groupby(keys)[col].mean().rename("detected")


def pct(x: float) -> str:
    return f"{100 * x:.1f}"


def contrasts(f: pd.DataFrame, col: str) -> pd.DataFrame:
    """Per arm x detector x budget: recall per config and paired gain vs 'none' with Holm-adjusted p."""
    ps = per_series(f, col=col).rename("recall").reset_index()
    rows = []
    for (arm, det, b), g in ps.groupby(["arm", "detector", "budget"]):
        w = g.pivot(index="series", columns="config", values="recall")
        pvals, recs = [], []
        for cfg in CONTRASTS:
            diff = (w[cfg] - w["none"]).to_numpy()
            m, lo, hi, legacy = boot(diff)
            p = sign_flip_p(diff)
            recs.append(
                {
                    "arm": arm,
                    "detector": det,
                    "budget": b,
                    "config": cfg,
                    "recall": w[cfg].mean(),
                    "gain": m,
                    "gain_lo": lo,
                    "gain_hi": hi,
                    "legacy_bootstrap_tail": legacy,
                    "p": p,
                }
            )
            pvals.append(p)
        for r, pa, old in zip(
            recs, holm(pvals), holm([x["legacy_bootstrap_tail"] for x in recs])
        ):
            r["legacy_holm"] = old
            r["p_holm"] = pa
        rows += recs
        rows.append(
            {
                "arm": arm,
                "detector": det,
                "budget": b,
                "config": "none",
                "recall": w["none"].mean(),
                "gain": 0.0,
                "gain_lo": 0.0,
                "gain_hi": 0.0,
                "p": np.nan,
                "p_holm": np.nan,
            }
        )
    return pd.DataFrame(rows)


def recall_table(gains: pd.DataFrame, arm: str, b: float) -> list[str]:
    L = ["| config | " + " | ".join(DETS) + " |", "|---|" + "---|" * len(DETS)]
    sub = gains[(gains.arm == arm) & (gains.budget == b)].set_index(
        ["config", "detector"]
    )
    for cfg in ["none"] + CONTRASTS:
        cells = []
        for d in DETS:
            r = sub.loc[(cfg, d)]
            if cfg == "none":
                cells.append(pct(r.recall))
            else:
                star = "*" if r.p_holm < 0.05 else ""
                cells.append(
                    f"{pct(r.recall)} ({r.gain * 100:+.1f} [{r.gain_lo * 100:+.1f}, {r.gain_hi * 100:+.1f}]){star}"
                )
        L.append(f"| {cfg} | " + " | ".join(cells) + " |")
    return L


def k1_lines(gains: pd.DataFrame) -> list[str]:
    single = gains[(gains.budget == 3.0) & gains.config.isin(SINGLE)]
    k1_pass = single[(single.gain >= 0.05) & (single.gain_lo > 0)]
    L = [
        f"- YES: {r.arm}, {r.detector}, {r.config}: {r.gain * 100:+.1f} pp [{r.gain_lo * 100:+.1f}, {r.gain_hi * 100:+.1f}]"
        for _, r in k1_pass.iterrows()
    ]
    if not L:
        L = [
            "- **NO single gate meets the criterion in either arm. K1 is triggered: report a null result on RQ1.**"
        ]
    best = single.loc[single.groupby("arm").gain.idxmax()]
    L += [
        f"- Largest single-gate gain in {r.arm}: {r.config} with {r.detector}, {r.gain * 100:+.1f} pp "
        f"[{r.gain_lo * 100:+.1f}, {r.gain_hi * 100:+.1f}]"
        for _, r in best.iterrows()
    ]
    return L


def k2_lines(gains: pd.DataFrame) -> list[str]:
    L = [
        "| arm | detector | time gain (pp) | value gain (pp) | Original inequality | With positivity |",
        "|---|---|---|---|---|---|",
    ]
    for (arm, d), g in gains[gains.budget == 3.0].groupby(["arm", "detector"]):
        t = g[g.config == "time"].iloc[0]
        v = g[g.config == "value"].iloc[0]
        original, ok = h1_rules(t.gain, v.gain)
        L.append(
            f"| {arm} | {d} | {t.gain * 100:+.1f} [{t.gain_lo * 100:+.1f}, {t.gain_hi * 100:+.1f}] | "
            f"{v.gain * 100:+.1f} [{v.gain_lo * 100:+.1f}, {v.gain_hi * 100:+.1f}] | {'yes' if original else 'no'} | {'yes' if ok else 'no'} |"
        )
    return L


def h3_lines(f: pd.DataFrame, col: str) -> list[str]:
    low3 = f[(f.arm == "low_main") & (f.budget == 3.0) & f.kind.isin(DOWN)]
    L = []
    for cfg in ("none", "all"):
        w = (
            per_series(low3[low3.config == cfg], col=col)
            .reset_index()
            .pivot(index="series", columns="detector", values="detected")
        )
        L += [
            f"Configuration `{cfg}`. CUSUM recall {pct(w['cusum'].mean())}%.",
            "",
            "| vs detector | its recall | CUSUM minus it (pp, 95% CI) | >= 5 pp and CI > 0 |",
            "|---|---|---|---|",
        ]
        allok = True
        for d in SINGLE_DAY:
            m, lo, hi, _ = boot((w["cusum"] - w[d]).to_numpy())
            ok = m >= 0.05 and lo > 0
            allok &= ok
            L.append(
                f"| {d} | {pct(w[d].mean())} | {m * 100:+.1f} [{lo * 100:+.1f}, {hi * 100:+.1f}] | {'yes' if ok else 'no'} |"
            )
        L += [
            "",
            f"**H3 ({cfg}): {'supported' if allok else 'not supported'}** (requires every row = yes).",
            "",
        ]
    return L


def kind_table(f: pd.DataFrame, arm: str, col: str, csv: Path) -> list[str]:
    sub = f[
        (f.arm == arm)
        & (f.budget == 3.0)
        & f.config.isin(["none", "all", "G2", "time"])
    ]
    t = sub.groupby(["detector", "config", "kind"])[col].mean().unstack("kind")
    t.to_csv(csv)
    L = [
        "| detector | config | " + " | ".join(t.columns) + " |",
        "|---|---|" + "---|" * len(t.columns),
    ]
    L += [
        f"| {d} | {cfg} | " + " | ".join(pct(v) for v in r) + " |"
        for (d, cfg), r in t.iterrows()
    ]
    return L


def main() -> None:
    f = pd.read_parquet(IN / "faults.parquet")
    c = pd.read_parquet(IN / "cells.parquet")
    cal = pd.read_csv(IN / "calibration.csv")
    L: list[str] = [
        "# M4 results (generated by scripts/m4_analyze.py from results/m4/)",
        "",
    ]
    n_series = f.groupby("arm").series.nunique().to_dict()
    L += [
        f"Series: {n_series}. Seeds: {f.seed.nunique()}. Faults per series per seed: 4. "
        f"Fault rows: {len(f):,}. Budgets: {[float(b) for b in sorted(f.budget.unique())]}.",
        "",
    ]

    # ---------------- calibration ----------------
    infeas = cal[~cal.feasible]
    L += [
        "## Calibration",
        "",
        f"- Cells: {len(cal)}; infeasible (budget not reachable on the grid): {len(infeas)}",
        f"- Cells where the threshold is at the lowest grid value (budget not binding): "
        f"{int((cal.grid_index == 0).sum())} ({', '.join(sorted(set(cal[cal.grid_index == 0].arm + ':' + cal[cal.grid_index == 0].detector)))})",
        "",
    ]

    # ---------------- recall table and contrasts ----------------
    gains = contrasts(f, "detected")
    alerts = c.groupby(["arm", "detector", "config", "budget"]).agg(
        n_alerts=("n_alerts", "sum"),
        n_false=("n_false", "sum"),
        days=("test_days", "sum"),
    )
    alerts["alerts_per_100"] = 100 * alerts.n_alerts / alerts.days
    alerts["false_per_100"] = 100 * alerts.n_false / alerts.days
    alerts["precision"] = 1 - alerts.n_false / alerts.n_alerts.where(
        alerts.n_alerts > 0
    )
    gains = gains.merge(
        alerts.reset_index(), on=["arm", "detector", "config", "budget"], how="left"
    )
    # Decompose matched alert volume and conditional delay by event stratum.
    # Unmatched days cannot be assigned a unique fault kind or duration.
    strata = ["arm", "detector", "config", "budget", "kind", "duration"]
    by = f.groupby(strata)
    metrics = by.agg(
        windows=("detected", "size"),
        recall=("detected", "mean"),
        recall_dir=("detected_dir", "mean"),
        matched_alerts=("window_alerts", "sum"),
    )
    metrics["median_delay_detected"] = f[f.detected].groupby(strata).delay.median()
    metrics["alerts_per_window"] = metrics.matched_alerts / metrics.windows
    np.testing.assert_array_equal(
        (alerts.n_alerts - alerts.n_false).sort_index(),
        metrics.matched_alerts.groupby(level=[0, 1, 2, 3]).sum().sort_index(),
    )
    metrics.to_csv(IN / "fault_strata.csv")
    L += [
        "Two-sided paired sign flips (49,999 draws, plus-one correction). Intervals use 2,000 series resamples.",
        "High-volume CUSUM at B=1 has an infeasible baseline. Treat its contrasts as descriptive.",
        "See fault_strata.csv for matched alerts, recall and conditional delay. Precision uses all alerts per cell.",
        "",
    ]
    gains.to_csv(IN / "recall_gains.csv", index=False)

    for b in (3.0, 1.0):
        for arm in ("low_main", "high_main"):
            L += [
                f"## Recall at budget B = {b:g}: {arm} (gain vs none in pp, 95% CI; * = Holm p < 0.05)",
                "",
            ]
            L += recall_table(gains, arm, b)
            sub = gains[(gains.arm == arm) & (gains.budget == b)].set_index(
                ["config", "detector"]
            )
            L += [
                "",
                f"Alerts per 100 monitor-days in the test period (precision) at B = {b:g}, {arm}:",
                "",
                "| config | " + " | ".join(DETS) + " |",
                "|---|" + "---|" * len(DETS),
            ]
            for cfg in ["none"] + CONTRASTS:
                cells = [
                    f"{sub.loc[(cfg, d)].alerts_per_100:.2f} ({sub.loc[(cfg, d)].precision:.2f})"
                    for d in DETS
                ]
                L.append(f"| {cfg} | " + " | ".join(cells) + " |")
            L.append("")

    L += [
        "## K1 (RQ1): does any single gate raise recall at B = 3 by >= 5 pp (CI excluding 0)?",
        "",
    ]
    L += k1_lines(gains) + [""]
    L += ["## K2 (RQ2): time-based {G3, G4} vs value-based {G1, G2} gain at B = 3", ""]
    L += k2_lines(gains) + [""]
    L += [
        "## H3 (RQ3): Poisson CUSUM vs single-day detectors on low-count downward faults at B = 3",
        "",
    ]
    L += h3_lines(f, "detected")

    # ---------------- by fault kind and duration ----------------
    for arm in ("low_main", "high_main"):
        L += [
            f"## Recall by fault kind at B = 3: {arm} (configs none / G2 / time / all)",
            "",
        ]
        L += kind_table(f, arm, "detected", IN / f"recall_by_kind_{arm}.csv") + [""]
        dur = (
            f[(f.arm == arm) & (f.budget == 3.0) & (f.config == "none")]
            .groupby(["detector", "kind", "duration"])
            .detected.mean()
        )
        dur.unstack("duration").to_csv(IN / f"recall_by_duration_{arm}.csv")

    det = f[
        (f.budget == 3.0) & f.detected & f.config.isin(["none", "all", "G4", "time"])
    ]
    dl = det.groupby(["arm", "detector", "config"]).delay.median().unstack("config")
    dl.to_csv(IN / "median_delay.csv")
    L += [
        "## Median detection delay in days (detected faults, B = 3)",
        "",
        "| arm | detector | " + " | ".join(dl.columns) + " |",
        "|---|---|" + "---|" * len(dl.columns),
    ]
    for (arm, d), r in dl.iterrows():
        L.append(f"| {arm} | {d} | " + " | ".join(f"{v:.0f}" for v in r) + " |")

    # ---------------- post-hoc sensitivity: direction-aware matching ----------------
    gd = contrasts(f, "detected_dir")
    gd.to_csv(IN / "recall_gains_direction_aware.csv", index=False)
    L += [
        "",
        "## Post-hoc sensitivity: direction-aware matching",
        "",
        "A fault counts as detected only if an emitted alert in [s, e + 2] has the fault's direction. "
        "Thresholds and emitted alerts are unchanged; only the credit for detections changes.",
        "",
    ]
    for arm in ("low_main", "high_main"):
        L += [
            f"### Recall at B = 3, {arm}, direction-aware (gain vs none in pp, 95% CI; * = Holm p < 0.05)",
            "",
        ]
        L += recall_table(gd, arm, 3.0) + [""]
    L += ["### K1, direction-aware", ""] + k1_lines(gd) + [""]
    L += ["### K2, direction-aware", ""] + k2_lines(gd) + [""]
    L += ["### H3, direction-aware", ""] + h3_lines(f, "detected_dir")
    for arm in ("low_main", "high_main"):
        L += [f"### Recall by fault kind at B = 3, {arm}, direction-aware", ""]
        L += kind_table(
            f, arm, "detected_dir", IN / f"recall_by_kind_direction_aware_{arm}.csv"
        ) + [""]

    # ---------------- post-hoc: does the budget hold in the test period? ----------------
    fr = c.groupby(["arm", "budget", "detector", "config"])[
        ["n_false", "test_days"]
    ].sum()
    fr = (100 * fr.n_false / fr.test_days).unstack("config")[
        ["none", "G2", "G4", "time", "all"]
    ]
    fr.to_csv(IN / "test_false_rate.csv")
    L += [
        "## Post-hoc check: test-period false alerts per 100 monitor-days",
        "",
        "Budget was set on the clean calibration year. Test-period false alerts include after-effects of "
        "faults that fall outside [s, e + 2].",
        "",
        "| arm | budget | detector | none | G2 | G4 | time | all |",
        "|---|---|---|---|---|---|---|---|",
    ]
    L += [
        f"| {a} | {b:g} | {d} | " + " | ".join(f"{v:.2f}" for v in r) + " |"
        for (a, b, d), r in fr.iterrows()
    ]

    (IN / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
