"""Detectors. Each returns a signed daily score using only data before day t (up = positive).

A detector signals on day t when |score_t| >= k; k is set by budget calibration.
Shared expected value lambda_t = level_t * dow_t, where
  dow_t   = day-of-week multiplier from the trailing 52 weeks (364 days),
  level_t = mean of the deseasonalised series over the trailing 28 days.
"""
from __future__ import annotations

import warnings

import numpy as np
from scipy import stats

LEVEL_WIN, DISP_WIN, DOW_WIN = 28, 56, 364   # 364 = 52 full weeks, so every weekday is counted equally
SD_FLOOR = 0.5
SCORE_CAP = 50.0
DETECTORS = ("rolling_z", "sarima", "poisson", "negbin", "c_chart", "cusum")
CUSUM_SHIFT = 2.0   # Poisson CUSUM designed for a doubling (up) or halving (down) of the expected count


def _trailing_sum(a: np.ndarray, win: int) -> tuple[np.ndarray, np.ndarray]:
    """Sum and count of a[u] for u in [t-win, t-1], for every t (prefix-sum based)."""
    cs = np.concatenate([[0.0], np.cumsum(a, dtype=float)])
    t = np.arange(len(a))
    lo = np.maximum(t - win, 0)
    return cs[t] - cs[lo], (t - lo).astype(float)


def dow_multipliers(x: np.ndarray, dow: np.ndarray, win: int = DOW_WIN) -> np.ndarray:
    """Multiplier for day t's weekday, from the trailing `win` days; 1.0 when undefined. Clipped to [0.2, 5]."""
    x = x.astype(float)
    tot_s, tot_n = _trailing_sum(x, win)
    mult = np.ones(len(x))
    for d in range(7):
        ind = (dow == d).astype(float)
        s, _ = _trailing_sum(x * ind, win)
        n, _ = _trailing_sum(ind, win)
        sel = dow == d
        with np.errstate(divide="ignore", invalid="ignore"):
            m = (s / n) / (tot_s / tot_n)
        mult[sel] = np.where(np.isfinite(m[sel]) & (m[sel] > 0), m[sel], 1.0)
    return np.clip(mult, 0.2, 5.0)


def expected(x: np.ndarray, dow: np.ndarray) -> dict[str, np.ndarray]:
    """Shared quantities: dow multiplier, deseasonalised series, lambda, trailing sd and dispersion."""
    mult = dow_multipliers(x, dow)
    y = x / mult
    s, n = _trailing_sum(y, LEVEL_WIN)
    s2, _ = _trailing_sum(y ** 2, LEVEL_WIN)
    with np.errstate(divide="ignore", invalid="ignore"):
        level = np.where(n > 0, s / n, np.nan)
        sd = np.sqrt(np.maximum(np.where(n > 1, s2 / n - level ** 2, np.nan), 0))
    ds, dn = _trailing_sum(y, DISP_WIN)
    ds2, _ = _trailing_sum(y ** 2, DISP_WIN)
    with np.errstate(divide="ignore", invalid="ignore"):
        dmean = ds / dn
        dvar = ds2 / dn - dmean ** 2
        phi = np.where(dmean > 0, dvar / dmean, 1.0)
    return {"mult": mult, "y": y, "lam": level * mult, "level": level, "sd": sd, "phi": np.maximum(phi, 1.0)}


def _tail_score(pu: np.ndarray, pl: np.ndarray) -> np.ndarray:
    """Signed -log10 tail probability: positive if the upper tail is smaller."""
    with np.errstate(divide="ignore"):
        up = -np.log10(np.clip(pu, 1e-300, 1))
        dn = -np.log10(np.clip(pl, 1e-300, 1))
    return np.clip(np.where(pu < pl, up, -dn), -SCORE_CAP, SCORE_CAP)


def score_rolling_z(x, e):
    return np.clip((e["y"] - e["level"]) / np.maximum(e["sd"], SD_FLOOR), -SCORE_CAP, SCORE_CAP)


def score_poisson(x, e):
    lam = np.maximum(e["lam"], 1e-9)
    return _tail_score(stats.poisson.sf(x - 1, lam), stats.poisson.cdf(x, lam))


def score_negbin(x, e):
    lam, phi = np.maximum(e["lam"], 1e-9), e["phi"]
    pois = phi <= 1.0 + 1e-9
    n = np.where(pois, 1.0, lam / np.maximum(phi - 1, 1e-9))
    p = np.where(pois, 0.5, 1 / phi)
    pu = np.where(pois, stats.poisson.sf(x - 1, lam), stats.nbinom.sf(x - 1, n, p))
    pl = np.where(pois, stats.poisson.cdf(x, lam), stats.nbinom.cdf(x, n, p))
    return _tail_score(pu, pl)


def score_c_chart(x, e):
    c = e["lam"]
    return np.clip((x - c) / np.sqrt(np.maximum(c, 0.25)), -SCORE_CAP, SCORE_CAP)


class CusumScore:
    """Two-sided Poisson CUSUM with reset after each signal; signals depend on the threshold k.

    Log-likelihood-ratio increments against expected lambda_t, designed for a shift by factor delta:
      up:   w+ = x ln(delta)   - lambda (delta - 1)
      down: w- = x ln(1/delta) - lambda (1/delta - 1)
    S = max(0, S_prev + w). When S >= k the day signals (up or down) and that side resets to 0.
    """

    def __init__(self, x, lam, delta: float = CUSUM_SHIFT):
        lam_ok = np.isfinite(lam)
        lam0 = np.nan_to_num(lam, nan=0.0)
        self.wu = np.where(lam_ok, x * np.log(delta) - lam0 * (delta - 1), 0.0)
        self.wd = np.where(lam_ok, x * np.log(1 / delta) - lam0 * (1 / delta - 1), 0.0)

    def statistics(self, k: float = np.inf) -> tuple[np.ndarray, np.ndarray]:
        su = sd = 0.0
        up, dn = np.zeros(len(self.wu)), np.zeros(len(self.wu))
        for t in range(len(self.wu)):
            su = max(0.0, su + self.wu[t])
            sd = max(0.0, sd + self.wd[t])
            up[t], dn[t] = su, sd
            if su >= k:
                su = 0.0
            if sd >= k:
                sd = 0.0
        return up, dn

    def signals(self, k: float, mask: np.ndarray) -> np.ndarray:
        up, dn = self.statistics(k)
        sig = np.where(up >= k, 1, np.where(dn >= k, -1, 0)).astype(np.int8)
        sig[(up >= k) & (dn >= k)] = np.where(up >= dn, 1, -1)[(up >= k) & (dn >= k)]
        sig[mask] = 0
        return sig

    def grid(self) -> np.ndarray:
        return np.geomspace(0.5, SCORE_CAP, 80)


def score_cusum(x, e, delta: float = CUSUM_SHIFT) -> "CusumScore":
    return CusumScore(x, e["lam"], delta)


def fit_sarima(x_warm: np.ndarray):
    """Fit SARIMA(1,1,1)(1,1,1,7) once on the warm-up period. Returns (results, residual sd)."""
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = SARIMAX(x_warm.astype(float), order=(1, 1, 1), seasonal_order=(1, 1, 1, 7),
                      enforce_stationarity=False, enforce_invertibility=False).fit(disp=False, maxiter=50)
    resid = res.resid[14:]
    return res, float(max(np.std(resid), SD_FLOOR))


def score_sarima(x, fitted) -> np.ndarray:
    """One-step-ahead residuals over the full window with parameters fixed from the warm-up fit."""
    res, sd = fitted
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pred = res.apply(x.astype(float)).fittedvalues
    return np.clip((x - pred) / sd, -SCORE_CAP, SCORE_CAP)


def all_scores(x: np.ndarray, dow: np.ndarray, sarima_fit=None) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Scores of every detector on series x, plus lambda (used by gate G1 and fault injection)."""
    e = expected(x, dow)
    out = {"rolling_z": score_rolling_z(x, e), "poisson": score_poisson(x, e),
           "negbin": score_negbin(x, e), "c_chart": score_c_chart(x, e), "cusum": score_cusum(x, e)}
    if sarima_fit is not None:
        out["sarima"] = score_sarima(x, sarima_fit)
    for k in out:
        if isinstance(out[k], np.ndarray):
            out[k] = np.nan_to_num(out[k], nan=0.0)
    return out, np.nan_to_num(e["lam"], nan=0.0)
