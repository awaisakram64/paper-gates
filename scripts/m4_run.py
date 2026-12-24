"""M4: full experiment run under analysis plan v1.0. Writes raw outcomes to results/m4/.

Usage: python scripts/m4_run.py [--workers N]
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gates.detectors import DETECTORS  # noqa: E402
from gates.evaluate import k_grid, select_index  # noqa: E402
from gates.experiment import (
    CAL_HI,
    CAL_LO,
    MAGNITUDE,
    SEEDS,
    calibration_pass,
    clean_pass,
    test_pass,
)  # noqa: E402
from gates.gating import CONFIGS  # noqa: E402
from gates.series import build_arms  # noqa: E402

OUT = ROOT / "results" / "m4"
BUDGETS = (3.0, 1.0)
CUSUM_GRID = np.geomspace(0.5, 50, 80)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    arms = build_arms()
    log = lambda msg: print(f"[{time.time() - t0:6.0f}s] {msg}", flush=True)  # noqa: E731
    calib_rows, all_faults, all_cells = [], [], []

    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for arm_name in ("low_main", "high_main"):
            arm = arms[arm_name]
            dow, mask = arm.dates.dayofweek.to_numpy(), arm.mask
            clean = list(
                ex.map(clean_pass, [(x, dow) for x in arm.values], chunksize=4)
            )
            log(f"{arm_name}: clean pass done ({len(clean)} series)")

            grids = {
                d: k_grid([c["scores"][d] for c in clean], CAL_LO, CAL_HI)
                for d in DETECTORS
                if d != "cusum"
            }
            grids["cusum"] = CUSUM_GRID
            res = list(
                ex.map(
                    calibration_pass,
                    [(x, c, mask, grids) for x, c in zip(arm.values, clean)],
                    chunksize=4,
                )
            )
            days = sum(r[1] for r in res)
            ks = {}
            for det in DETECTORS:
                for cfg in CONFIGS:
                    rate = 100.0 * sum(r[0][det][cfg] for r in res) / days
                    for b in BUDGETS:
                        j, feasible = select_index(rate, b)
                        ks[(det, cfg, b)] = float(grids[det][j])
                        calib_rows.append(
                            {
                                "arm": arm_name,
                                "detector": det,
                                "config": cfg,
                                "budget": b,
                                "k": float(grids[det][j]),
                                "clean_rate_per_100": float(rate[j]),
                                "feasible": feasible,
                                "grid_index": j,
                                "grid_size": len(rate),
                            }
                        )
            log(f"{arm_name}: calibration done ({len(ks)} thresholds)")

            tasks = [
                (i, x, c, dow, mask, ks, arm_name)
                for i, (x, c) in enumerate(zip(arm.values, clean))
            ]
            for n, (fr, cr) in enumerate(ex.map(test_pass, tasks, chunksize=2), 1):
                all_faults.extend(fr)
                all_cells.extend(cr)
                if n % 25 == 0:
                    log(f"{arm_name}: test pass {n}/{len(tasks)} series")

    pd.DataFrame(calib_rows).to_csv(OUT / "calibration.csv", index=False)
    pd.DataFrame(
        all_faults,
        columns=[
            "arm",
            "series",
            "seed",
            "detector",
            "config",
            "budget",
            "kind",
            "duration",
            "direction",
            "detected",
            "detected_dir",
            "delay",
            "order",
            "window_alerts",
        ],
    ).to_parquet(OUT / "faults.parquet")
    pd.DataFrame(
        all_cells,
        columns=[
            "arm",
            "series",
            "seed",
            "detector",
            "config",
            "budget",
            "n_alerts",
            "n_false",
            "test_days",
        ],
    ).to_parquet(OUT / "cells.parquet")
    meta = {
        "plan": "analysis_plan.md v1.0",
        "seeds": list(SEEDS),
        "budgets": list(BUDGETS),
        "magnitudes": MAGNITUDE,
        "series": {k: len(v.ids) for k, v in arms.items()},
        "runtime_s": round(time.time() - t0),
        "workers": a.workers,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": __import__("scipy").__version__,
        "statsmodels": __import__("statsmodels").__version__,
    }
    (OUT / "run_meta.json").write_text(json.dumps(meta, indent=2))
    log(f"done: {len(all_faults):,} fault rows, {len(all_cells):,} cell rows")


if __name__ == "__main__":
    main()
