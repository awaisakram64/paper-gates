"""Seeded fault injection into the test period.

Value rules (keep integers and the series' own noise):
- factor < 1 (drop, downward shift): binomial thinning, x' ~ Binomial(x, factor)
- factor > 1 (spike, upward shift):   x' = x + Poisson(lambda_t * (factor - 1))
- outage:                             x' = 0
- double firing:                      x' = 2x
Magnitude m is symmetric on the log scale: up factor (1 + m), down factor 1 / (1 + m).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DURATIONS = (1, 3, 7, 14)
OUTAGE_DURATIONS = (1, 2, 3, 7)
SHIFT_DURATION = 28
TYPES = ("spike", "drop", "shift_up", "shift_down", "outage", "double")
MIN_GAP = 21
N_FAULTS = 4


@dataclass(frozen=True)
class Fault:
    kind: str
    start: int      # inclusive, index into the full window
    end: int        # inclusive
    factor: float   # 0 for outage, 2 for double firing

    @property
    def direction(self) -> int:
        return 1 if self.factor > 1 else -1


def _duration(kind: str, rng: np.random.Generator) -> int:
    if kind.startswith("shift"):
        return SHIFT_DURATION
    if kind == "outage":
        return int(rng.choice(OUTAGE_DURATIONS))
    return int(rng.choice(DURATIONS))


def _factor(kind: str, m: float) -> float:
    return {"spike": 1 + m, "shift_up": 1 + m, "drop": 1 / (1 + m), "shift_down": 1 / (1 + m),
            "outage": 0.0, "double": 2.0}[kind]


def place_faults(test_start: int, test_end: int, mask: np.ndarray, m: float,
                 rng: np.random.Generator, n: int = N_FAULTS, kinds=TYPES) -> list[Fault]:
    """Place n non-overlapping faults in [test_start, test_end], >= MIN_GAP days apart, avoiding masked days."""
    for _ in range(1000):
        faults, ok = [], True
        for _k in range(n):
            kind = str(rng.choice(kinds))
            d = _duration(kind, rng)
            for _try in range(200):
                s = int(rng.integers(test_start, test_end - d + 2))
                e = s + d - 1
                if mask[s:e + 1].any():
                    continue
                if all(s > f.end + MIN_GAP or e < f.start - MIN_GAP for f in faults):
                    faults.append(Fault(kind, s, e, _factor(kind, m)))
                    break
            else:
                ok = False
                break
        if ok:
            return sorted(faults, key=lambda f: f.start)
    raise RuntimeError("could not place faults")


def apply_faults(x: np.ndarray, lam: np.ndarray, faults: list[Fault], rng: np.random.Generator) -> np.ndarray:
    """Return a faulted copy of integer series x. lam is the clean expected value per day."""
    y = x.copy()
    for f in faults:
        sl = slice(f.start, f.end + 1)
        if f.kind == "outage":
            y[sl] = 0
        elif f.kind == "double":
            y[sl] = 2 * x[sl]
        elif f.factor < 1:
            y[sl] = rng.binomial(x[sl], f.factor)
        else:
            y[sl] = x[sl] + rng.poisson(np.maximum(lam[sl], 0) * (f.factor - 1))
    return y
