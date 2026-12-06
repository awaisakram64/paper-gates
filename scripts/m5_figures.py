"""Paper figures (M5). Reads results/m4/frontier.csv and recomputes the GA4 daily alert series.

fig_frontier.pdf: recall (direction-aware) vs clean false alerts per 100 monitor-days for four configurations,
                  two arms x three detectors. Dotted verticals: budgets B = 1 and B = 3.
fig_ga4.pdf:      daily alerts per 100 GA4 segments with M5 thresholds for B = 3 (from scripts/m4_ga4_case.py).
Okabe-Ito colours plus distinct line styles, so the figures read in greyscale.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "paper" / "figures"
STYLE = {"none": ("#000000", "-", "no gates"), "G4": ("#0072B2", "-.", "G4 cooldown"),
         "G2": ("#D55E00", "--", "G2 drop-only"), "all": ("#009E73", ":", "all four")}
DET_LABEL = {"rolling_z": "Rolling z", "poisson": "Poisson band", "cusum": "Poisson CUSUM", "c_chart": "c-chart"}
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7, "pdf.fonttype": 42})


def frontier() -> None:
    fr = pd.read_csv(ROOT / "results" / "m4" / "frontier.csv")
    dets = ["rolling_z", "poisson", "cusum"]
    fig, axes = plt.subplots(2, 3, figsize=(6.5, 3.1), sharex=True, sharey=True)
    for i, (arm, name) in enumerate((("low_main", "low-count"), ("high_main", "high-volume"))):
        for j, det in enumerate(dets):
            ax = axes[i, j]
            for cfg, (c, ls, lab) in STYLE.items():
                d = fr[(fr.arm == arm) & (fr.detector == det) & (fr.config == cfg) & (fr.clean_rate_per_100 > 0)]
                d = d.sort_values("clean_rate_per_100")
                ax.plot(d.clean_rate_per_100, 100 * d.recall_dir, color=c, ls=ls, lw=1.3, label=lab)
            for b in (1, 3):
                ax.axvline(b, color="#888888", lw=0.6, ls=":")
            ax.set_xscale("log")
            ax.set_xlim(0.1, 50)
            ax.set_ylim(0, 100)
            ax.grid(alpha=0.2, lw=0.5)
            ax.set_title(f"{DET_LABEL[det]}, {name}")
    for ax in axes[:, 0]:
        ax.set_ylabel("recall (%)")
    axes[0, 0].legend(frameon=False, loc="upper left")
    fig.supxlabel("false alerts per 100 monitor-days on the clean calibration year (log scale)", fontsize=8)
    fig.tight_layout(pad=0.3)
    fig.savefig(OUT / "fig_frontier.pdf")
    fig.savefig(OUT / "fig_frontier.png", dpi=200)
    plt.close(fig)


def ga4() -> None:
    from m4_ga4_case import HOLIDAY, REGIME_ARM, WARM, load_segments  # same definitions as the case study
    from gates.detectors import CusumScore, all_scores, expected
    from gates.gating import CONFIGS, apply_gates, raw_signals

    dates, series, regime = load_segments()
    cal = pd.read_csv(ROOT / "results" / "m4" / "calibration.csv").set_index(["arm", "detector", "config", "budget"]).k
    dow = dates.dayofweek.to_numpy()
    mask = np.zeros(len(dates), bool)
    mask[:WARM] = True
    mask[(dates.month == 12) & dates.day.isin([24, 25, 26])] = True
    acc, n = {}, {r: 0 for r in REGIME_ARM}
    for seg, x in series.items():
        r = regime[seg]
        n[r] += 1
        scores, lam = all_scores(x, dow)
        lc = expected(x, dow)["lam"].copy()
        lc[:WARM] = np.nan
        scores["cusum"] = CusumScore(x, lc)
        for det in ("c_chart", "cusum"):
            for cfg in ("none", "all"):
                a = apply_gates(raw_signals(scores[det], cal[(REGIME_ARM[r], det, cfg, 3.0)], mask), lam, CONFIGS[cfg])
                acc[(r, det, cfg)] = acc.get((r, det, cfg), np.zeros(len(dates))) + (a != 0)
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 2.5), sharex=True)
    for ax, r in zip(axes, REGIME_ARM):
        for det, c in (("c_chart", "#0072B2"), ("cusum", "#D55E00")):
            for cfg, ls in (("none", "-"), ("all", ":")):
                y = 100 * acc[(r, det, cfg)] / n[r]
                y[mask] = np.nan
                ax.plot(dates, y, color=c, ls=ls, lw=1.1, label=f"{DET_LABEL[det]}, {'no gates' if cfg == 'none' else 'all four'}")
        ax.axvspan(*HOLIDAY, color="#bbbbbb", alpha=0.35, lw=0)
        ax.set_title(f"{r.replace('_', '-')} segments (n = {n[r]})")
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        ax.grid(alpha=0.2, lw=0.5)
    axes[0].set_ylabel("alerts / 100 segments")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, frameon=False, ncol=4, loc="lower center")
    fig.tight_layout(pad=0.3, rect=(0, 0.1, 1, 1))
    fig.savefig(OUT / "fig_ga4.pdf")
    fig.savefig(OUT / "fig_ga4.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    frontier()
    ga4()
    print("wrote", sorted(p.name for p in OUT.iterdir()))
