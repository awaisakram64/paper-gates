"""Draft frontier figures from results/m4/frontier.csv (final styling in M5).

One figure per arm and matching rule: six panels (detectors), recall against clean-period false alerts
per 100 monitor-days, for configurations none / G4 / G2 / all. Dotted lines mark the budgets B = 1 and B = 3.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
IN = ROOT / "results" / "m4"
OUT = IN / "figures"
DETS = ["rolling_z", "sarima", "poisson", "negbin", "c_chart", "cusum"]
STYLE = {"none": ("#000000", "-"), "G4": ("#0072B2", "-"), "G2": ("#D55E00", "--"), "all": ("#009E73", ":")}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    fr = pd.read_csv(IN / "frontier.csv")
    for arm in ("low_main", "high_main"):
        for col, label in (("recall", "pre-registered matching"), ("recall_dir", "direction-aware matching")):
            fig, axes = plt.subplots(2, 3, figsize=(10, 6), sharex=True, sharey=True)
            for ax, det in zip(axes.flat, DETS):
                for cfg, (color, ls) in STYLE.items():
                    d = fr[(fr.arm == arm) & (fr.detector == det) & (fr.config == cfg)].sort_values("clean_rate_per_100")
                    d = d[d.clean_rate_per_100 > 0]
                    ax.plot(d.clean_rate_per_100, 100 * d[col], color=color, ls=ls, lw=1.5, label=cfg)
                for b in (1, 3):
                    ax.axvline(b, color="#888888", lw=0.8, ls=":")
                ax.set_xscale("log")
                ax.set_xlim(0.1, 50)
                ax.set_ylim(0, 100)
                ax.set_title(det, fontsize=10)
                ax.grid(alpha=0.2)
            for ax in axes[1]:
                ax.set_xlabel("clean false alerts per 100 monitor-days")
            for ax in axes[:, 0]:
                ax.set_ylabel("recall (%)")
            axes[0, 0].legend(frameon=False, fontsize=8)
            fig.suptitle(f"{arm}: recall vs false-alert rate ({label})", fontsize=11)
            fig.tight_layout()
            stem = f"frontier_{arm}_{col}"
            fig.savefig(OUT / f"{stem}.png", dpi=150)
            fig.savefig(OUT / f"{stem}.pdf")
            plt.close(fig)
            print(f"wrote {stem}")


if __name__ == "__main__":
    main()
