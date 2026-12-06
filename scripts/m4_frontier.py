"""M4 secondary evidence (analysis plan v1.0, section 6): alerts-vs-recall frontiers over the k grid.

For every arm x detector x configuration and every third threshold of the calibration grid
(every fourth for CUSUM), records:
  - clean_rate_per_100: false alerts per 100 monitor-days on the clean calibration year (the budget axis)
  - recall and recall_dir: share of planted test faults detected (pre-registered and direction-aware rule)
  - test_false_per_100: false alerts per 100 monitor-days in the faulted test year
Fault placement and values are identical to scripts/m4_run.py. Writes results/m4/frontier.csv.

Usage: python scripts/m4_frontier.py [--workers N]
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from gates.detectors import DETECTORS  # noqa: E402
from gates.evaluate import k_grid  # noqa: E402
from gates.experiment import CAL_HI, CAL_LO, calibration_pass, clean_pass, frontier_pass  # noqa: E402
from gates.gating import CONFIGS  # noqa: E402
from gates.series import build_arms  # noqa: E402

OUT = ROOT / "results" / "m4"
CUSUM_GRID = np.geomspace(0.5, 50, 80)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()
    t0 = time.time()
    arms = build_arms()
    log = lambda msg: print(f"[{time.time() - t0:6.0f}s] {msg}", flush=True)  # noqa: E731
    rows = []
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for arm_name in ("low_main", "high_main"):
            arm = arms[arm_name]
            dow, mask = arm.dates.dayofweek.to_numpy(), arm.mask
            clean = list(ex.map(clean_pass, [(x, dow) for x in arm.values], chunksize=4))
            grids = {d: k_grid([c["scores"][d] for c in clean], CAL_LO, CAL_HI)[::3] for d in DETECTORS if d != "cusum"}
            grids["cusum"] = CUSUM_GRID[::4]
            res = list(ex.map(calibration_pass, [(x, c, mask, grids) for x, c in zip(arm.values, clean)], chunksize=4))
            cal_days = sum(r[1] for r in res)
            log(f"{arm_name}: calibration rates done")
            tasks = [(i, x, c, dow, mask, grids, arm_name) for i, (x, c) in enumerate(zip(arm.values, clean))]
            tot, test_days = None, 0
            for n, (sums, days) in enumerate(ex.map(frontier_pass, tasks, chunksize=1), 1):
                tot = sums if tot is None else {key: tot[key] + v for key, v in sums.items()}
                test_days += days
                if n % 25 == 0:
                    log(f"{arm_name}: frontier {n}/{len(tasks)} series")
            for det in DETECTORS:
                for cfg in CONFIGS:
                    clean_rate = 100.0 * sum(r[0][det][cfg] for r in res) / cal_days
                    s = tot[(det, cfg)]
                    for j, k in enumerate(grids[det]):
                        rows.append({"arm": arm_name, "detector": det, "config": cfg, "k": float(k),
                                     "clean_rate_per_100": float(clean_rate[j]),
                                     "recall": s[j, 0] / s[j, 2], "recall_dir": s[j, 1] / s[j, 2],
                                     "test_false_per_100": 100.0 * s[j, 3] / test_days})
    pd.DataFrame(rows).to_csv(OUT / "frontier.csv", index=False)
    log(f"done: {len(rows)} frontier points")


if __name__ == "__main__":
    main()
