"""GA4 case study (analysis plan v1.0 data table + Amendment A2). Descriptive only: no planted faults, no recall.

Segments: event x device x country daily counts from data/interim/ga4_daily_counts.csv (92 days, 2020-11-01 to
2021-01-31). A segment enters if its M2 regime is low_count (mean 0.5-5/day) or high_volume (mean > 50/day) and
it is active from the first week (first nonzero day within the first 7 days).
Adaptations to the short history (declared before running):
  - the first 28 days are warm-up and never alert; 24-26 December is masked as in M5;
  - weekday multipliers use the available trailing history (the trailing-sum helper is expanding at the start);
  - the CUSUM starts accumulating on day 28;
  - SARIMA is dropped (no year of warm-up to fit it).
Thresholds are copied unchanged from the M5 calibration (results/m4/calibration.csv): low_count segments use
low_main thresholds, high_volume segments use high_main thresholds.
Outputs: alerts per 100 segment-days by regime x detector x configuration (95% CI from a 7-day block bootstrap
over days, because all segments share one store), share of downward alerts, and the share of alerts that fall in
the Christmas-New Year fortnight (2020-12-21 to 2021-01-03, a calendar window, not chosen from the data).
Writes results/m4/ga4_case.csv, results/m4/ga4_case.md and results/m4/figures/ga4_daily_alerts.(png|pdf).
"""
from __future__ import annotations

import sys
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gates.detectors import CusumScore, all_scores, expected  # noqa: E402
from gates.gating import CONFIGS, apply_gates, raw_signals  # noqa: E402

OUT = ROOT / "results" / "m4"
WARM = 28
DETS = ["rolling_z", "poisson", "negbin", "c_chart", "cusum"]
SHOW = ["none", "G1", "G2", "G3", "G4", "value", "time", "all"]
REGIME_ARM = {"low_count": "low_main", "high_volume": "high_main"}
HOLIDAY = (pd.Timestamp("2020-12-21"), pd.Timestamp("2021-01-03"))
RNG_SEED, N_BOOT, BLOCK = 20261208, 2000, 7


def load_segments() -> tuple[pd.DatetimeIndex, dict[str, np.ndarray], dict[str, str]]:
    df = pd.read_csv(Path(os.environ.get("GATES_DATA_DIR", ROOT / "data")) / "interim" / "ga4_daily_counts.csv", parse_dates=["date"])
    df["seg"] = df.event_name + "|" + df.device_category.astype(str) + "|" + df.country.astype(str)   # M2 label format
    wide = df.pivot_table(index="date", columns="seg", values="events", aggfunc="sum", fill_value=0)
    dates = pd.date_range("2020-11-01", "2021-01-31", freq="D")
    wide = wide.reindex(dates, fill_value=0)
    prof = pd.read_csv(ROOT / "results" / "m2" / "ga4_segment_profile.csv", index_col=0)
    prof = prof[prof.level == "event x device x country"]
    keep = {}
    for seg, row in prof.iterrows():
        if row.regime in REGIME_ARM and seg in wide.columns:
            x = wide[seg].to_numpy()
            nz = np.flatnonzero(x)
            if nz.size and nz[0] < 7:
                keep[seg] = row.regime
    return dates, {s: wide[s].to_numpy().astype(int) for s in keep}, keep


def block_ci(daily_alerts: np.ndarray, daily_n: np.ndarray) -> tuple[float, float]:
    """95% CI of 100 * sum(alerts) / sum(segment-days), resampling 7-day blocks of days."""
    rng = np.random.default_rng(RNG_SEED)
    nb = int(np.ceil(len(daily_alerts) / BLOCK))
    starts = rng.integers(0, len(daily_alerts) - BLOCK + 1, (N_BOOT, nb))
    idx = (starts[:, :, None] + np.arange(BLOCK)).reshape(N_BOOT, -1)
    r = 100 * daily_alerts[idx].sum(1) / daily_n[idx].sum(1)
    return tuple(np.percentile(r, [2.5, 97.5]))


def main() -> None:
    dates, series, regime = load_segments()
    cal = pd.read_csv(OUT / "calibration.csv").set_index(["arm", "detector", "config", "budget"]).k
    dow = dates.dayofweek.to_numpy()
    mask = np.zeros(len(dates), bool)
    mask[:WARM] = True
    mask[(dates.month == 12) & dates.day.isin([24, 25, 26])] = True
    scored = ~mask
    in_hol = (dates >= HOLIDAY[0]) & (dates <= HOLIDAY[1])

    # daily alert counts per regime x budget x detector x config, plus downward counts
    acc: dict[tuple, np.ndarray] = {}
    down: dict[tuple, int] = {}
    n_seg = {r: 0 for r in REGIME_ARM}
    for seg, x in series.items():
        r = regime[seg]
        n_seg[r] += 1
        scores, lam = all_scores(x, dow)
        lam_cusum = expected(x, dow)["lam"].copy()
        lam_cusum[:WARM] = np.nan
        scores["cusum"] = CusumScore(x, lam_cusum)
        for b in (3.0, 1.0):
            for det in DETS:
                for cfg in SHOW:
                    k = cal[(REGIME_ARM[r], det, cfg, b)]
                    a = apply_gates(raw_signals(scores[det], k, mask), lam, CONFIGS[cfg])
                    key = (r, b, det, cfg)
                    acc[key] = acc.get(key, np.zeros(len(dates))) + (a != 0)
                    down[key] = down.get(key, 0) + int((a < 0).sum())

    rows = []
    for (r, b, det, cfg), daily in acc.items():
        d = daily[scored]
        n = np.full(d.size, n_seg[r], float)
        lo, hi = block_ci(d, n)
        tot = d.sum()
        rows.append({"regime": r, "segments": n_seg[r], "budget": b, "detector": det, "config": cfg,
                     "alerts_per_100": 100 * tot / n.sum(), "ci_lo": lo, "ci_hi": hi,
                     "share_down": down[(r, b, det, cfg)] / tot if tot else np.nan,
                     "share_in_holiday": daily[scored & in_hol].sum() / tot if tot else np.nan})
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "ga4_case.csv", index=False)

    hol_share_days = (scored & in_hol).sum() / scored.sum()
    L = ["# GA4 case study (generated by scripts/m4_ga4_case.py; descriptive, Amendment A2)", "",
         f"Segments: {n_seg}. Scored days: {int(scored.sum())} (warm-up {WARM} days and 24-26 Dec masked). "
         f"Thresholds from M5 calibration; SARIMA not run. Christmas-New Year fortnight = "
         f"{100 * hol_share_days:.1f}% of scored days.", ""]
    for b in (3.0, 1.0):
        for r in REGIME_ARM:
            sub = res[(res.regime == r) & (res.budget == b)].set_index(["config", "detector"])
            L += [f"## {r}, M5 thresholds for B = {b:g}: alerts per 100 segment-days [95% block-bootstrap CI]", "",
                  "| config | " + " | ".join(DETS) + " |", "|---|" + "---|" * len(DETS)]
            for cfg in SHOW:
                L.append(f"| {cfg} | " + " | ".join(
                    f"{sub.loc[(cfg, d)].alerts_per_100:.2f} [{sub.loc[(cfg, d)].ci_lo:.2f}, {sub.loc[(cfg, d)].ci_hi:.2f}]"
                    for d in DETS) + " |")
            L += ["", f"Share of alerts that are downward / share in the Christmas-New Year fortnight (B = {b:g}, {r}):", "",
                  "| config | " + " | ".join(DETS) + " |", "|---|" + "---|" * len(DETS)]
            for cfg in SHOW:
                L.append(f"| {cfg} | " + " | ".join(
                    f"{sub.loc[(cfg, d)].share_down:.2f} / {sub.loc[(cfg, d)].share_in_holiday:.2f}" for d in DETS) + " |")
            L.append("")
    (OUT / "ga4_case.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))

    # figure: daily alerts per 100 segments, B = 3, none vs all, c_chart and cusum
    (OUT / "figures").mkdir(exist_ok=True)
    fig, axes = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    for ax, r in zip(axes, REGIME_ARM):
        for det, color in (("c_chart", "#0072B2"), ("cusum", "#D55E00")):
            for cfg, ls in (("none", "-"), ("all", ":")):
                y = 100 * acc[(r, 3.0, det, cfg)] / n_seg[r]
                y[mask] = np.nan
                ax.plot(dates, y, color=color, ls=ls, lw=1.2, label=f"{det}, {cfg}")
        ax.axvspan(*HOLIDAY, color="#cccccc", alpha=0.4, lw=0)
        ax.set_ylabel("alerts per 100 segments")
        ax.set_title(f"GA4 {r} segments (n = {n_seg[r]}), M5 thresholds for B = 3", fontsize=10)
        ax.grid(alpha=0.2)
    axes[0].legend(frameon=False, fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(OUT / "figures" / "ga4_daily_alerts.png", dpi=150)
    fig.savefig(OUT / "figures" / "ga4_daily_alerts.pdf")


if __name__ == "__main__":
    main()
