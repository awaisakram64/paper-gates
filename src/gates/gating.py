"""Post-detection gates and the 12 gate configurations. Gates run in the order G1 -> G2 -> G3 -> G4."""
from __future__ import annotations

import numpy as np

V_MIN = 1.0           # G1: minimum expected value per day
OPPOSITE_WIN = 6      # G3: look-back for an opposite-direction emitted alert
COOLDOWN = 3          # G4: suppress new alerts within this many days of the last emitted alert

GATES = ("G1", "G2", "G3", "G4")
CONFIGS: dict[str, frozenset] = {
    "none": frozenset(),
    "G1": frozenset({"G1"}), "G2": frozenset({"G2"}), "G3": frozenset({"G3"}), "G4": frozenset({"G4"}),
    "all": frozenset(GATES),
    "all-G1": frozenset(GATES) - {"G1"}, "all-G2": frozenset(GATES) - {"G2"},
    "all-G3": frozenset(GATES) - {"G3"}, "all-G4": frozenset(GATES) - {"G4"},
    "value": frozenset({"G1", "G2"}), "time": frozenset({"G3", "G4"}),
}


def raw_signals(score: np.ndarray, k: float, mask: np.ndarray) -> np.ndarray:
    """+1 / -1 / 0 per day: detector signal before gates. Masked days never signal.
    `score` is a signed array, or an object with .signals(k, mask) (threshold-dependent detectors such as CUSUM)."""
    if hasattr(score, "signals"):
        return score.signals(k, mask)
    sig = np.where(np.abs(score) >= k, np.sign(score), 0).astype(np.int8)
    sig[mask] = 0
    return sig


def apply_gates(sig: np.ndarray, lam: np.ndarray, gates: frozenset) -> np.ndarray:
    """Return emitted alerts (+1 / -1 / 0) after the gates in `gates`."""
    out = sig.copy()
    if "G1" in gates:
        out[lam < V_MIN] = 0
    if "G2" in gates:
        out[out > 0] = 0
    if not ({"G3", "G4"} & gates):
        return out
    emitted = np.zeros_like(out)
    last_day = -10**9
    last_by_dir = {1: -10**9, -1: -10**9}
    for t in np.flatnonzero(out):
        d = int(out[t])
        if "G3" in gates and t - last_by_dir[-d] <= OPPOSITE_WIN:
            continue
        if "G4" in gates and t - last_day <= COOLDOWN:
            continue
        emitted[t] = d
        last_day = t
        last_by_dir[d] = t
    return emitted
