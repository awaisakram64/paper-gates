"""Known-answer tests for faults, detectors, gates, matching and calibration."""
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gates import detectors as D  # noqa: E402
from gates.evaluate import calibrate, match  # noqa: E402
from gates.faults import Fault, apply_faults, place_faults  # noqa: E402
from gates.gating import CONFIGS, apply_gates, raw_signals  # noqa: E402

T = 1095
DOW = np.arange(T) % 7
NOMASK = np.zeros(T, bool)


# ---------- faults ----------

def test_outage_sets_zero_and_leaves_rest():
    rng = np.random.default_rng(0)
    x = rng.poisson(5, T)
    f = [Fault("outage", 800, 802, 0.0)]
    y = apply_faults(x, np.full(T, 5.0), f, rng)
    assert (y[800:803] == 0).all()
    assert (np.delete(y, [800, 801, 802]) == np.delete(x, [800, 801, 802])).all()


def test_double_and_thinning_rules():
    rng = np.random.default_rng(1)
    x = rng.poisson(10, T)
    y = apply_faults(x, np.full(T, 10.0), [Fault("double", 900, 906, 2.0)], rng)
    assert (y[900:907] == 2 * x[900:907]).all()
    z = apply_faults(x, np.full(T, 10.0), [Fault("drop", 900, 906, 0.5)], rng)
    assert (z[900:907] <= x[900:907]).all()          # thinning never adds events


def test_spike_adds_expected_extra_events():
    rng = np.random.default_rng(2)
    x = np.full(T, 4)
    lam = np.full(T, 4.0)
    ys = [apply_faults(x, lam, [Fault("spike", 750, 1049, 2.0)], np.random.default_rng(s))[750:1050].mean()
          for s in range(20)]
    assert abs(np.mean(ys) - 8.0) < 0.2                # 4 + Poisson(4 * (2 - 1))


def test_placement_rules():
    mask = np.zeros(T, bool)
    mask[850:853] = True
    for s in range(50):
        fs = place_faults(730, T - 1, mask, 1.0, np.random.default_rng(s))
        assert len(fs) == 4
        for a, b in zip(fs, fs[1:]):
            assert b.start > a.end + 21
        for f in fs:
            assert 730 <= f.start and f.end <= T - 1 and not mask[f.start:f.end + 1].any()


def test_placement_is_seeded():
    a = place_faults(730, T - 1, NOMASK, 1.0, np.random.default_rng(7))
    b = place_faults(730, T - 1, NOMASK, 1.0, np.random.default_rng(7))
    assert a == b


# ---------- detectors ----------

def test_dow_multipliers_recover_weekly_pattern():
    pattern = np.array([1, 1, 1, 1, 1, 2, 2], float)
    x = np.tile(pattern * 10, T // 7 + 1)[:T]
    m = D.dow_multipliers(x, DOW)
    expected = pattern / pattern.mean()
    assert np.allclose(m[400:407], expected[DOW[400:407]], atol=1e-9)


def test_poisson_score_matches_scipy():
    e = {"lam": np.array([2.0])}
    s = D.score_poisson(np.array([8]), e)[0]
    assert s == pytest.approx(-np.log10(stats.poisson.sf(7, 2.0)))
    s0 = D.score_poisson(np.array([0]), {"lam": np.array([5.0])})[0]
    assert s0 == pytest.approx(np.log10(stats.poisson.cdf(0, 5.0)))      # negative: downward


def test_c_chart_formula_and_floor():
    assert D.score_c_chart(np.array([9]), {"lam": np.array([4.0])})[0] == pytest.approx(2.5)
    assert D.score_c_chart(np.array([1]), {"lam": np.array([0.0])})[0] == pytest.approx(2.0)  # sqrt floor 0.25


def test_negbin_reduces_to_poisson_without_overdispersion():
    x, lam = np.array([7]), np.array([3.0])
    a = D.score_negbin(x, {"lam": lam, "phi": np.array([1.0])})
    b = D.score_poisson(x, {"lam": lam})
    assert a[0] == pytest.approx(b[0])
    c = D.score_negbin(x, {"lam": lam, "phi": np.array([3.0])})
    assert 0 < c[0] < b[0]                                                # overdispersion -> less extreme


def test_scores_use_only_past_data():
    rng = np.random.default_rng(3)
    x = rng.poisson(5, T)
    s1, _ = D.all_scores(x, DOW)
    x2 = x.copy()
    x2[900:] = 1000                                                       # change the future only
    s2, _ = D.all_scores(x2, DOW)
    for k in s1:
        a, b = s1[k], s2[k]
        if hasattr(a, "statistics"):
            a, b = np.stack(a.statistics()), np.stack(b.statistics())
            assert np.allclose(a[:, :900], b[:, :900]), k
        else:
            assert np.allclose(a[:900], b[:900]), k


def test_c_chart_finds_planted_outage_without_gates():
    rng = np.random.default_rng(4)
    x = rng.poisson(5, T)
    f = [Fault("outage", 900, 902, 0.0)]
    y = apply_faults(x, np.full(T, 5.0), f, rng)
    s, lam = D.all_scores(y, DOW)
    alerts = apply_gates(raw_signals(s["c_chart"], 2.0, NOMASK), lam, CONFIGS["none"])
    assert match(alerts, f, 730, T - 1)["detected"] == [True]


# ---------- gates ----------

def _sig(days_signs, n=40):
    s = np.zeros(n, np.int8)
    for d, v in days_signs:
        s[d] = v
    return s


def test_g4_cooldown_merges_close_alerts():
    lam = np.full(40, 10.0)
    out = apply_gates(_sig([(10, -1), (12, -1), (16, -1)]), lam, CONFIGS["G4"])
    assert list(np.flatnonzero(out)) == [10, 16]                          # 12 is within 3 days; 16 is not


def test_g3_blocks_recent_opposite_direction():
    lam = np.full(40, 10.0)
    out = apply_gates(_sig([(10, 1), (15, -1), (24, -1)]), lam, CONFIGS["G3"])
    assert list(np.flatnonzero(out)) == [10, 24]                          # 15 is 5 days after an up alert


def test_g1_g2_value_gates():
    lam = np.full(40, 10.0)
    lam[5] = 0.5
    sig = _sig([(5, -1), (8, 1), (11, -1)])
    assert list(np.flatnonzero(apply_gates(sig, lam, CONFIGS["G1"]))) == [8, 11]
    assert list(np.flatnonzero(apply_gates(sig, lam, CONFIGS["G2"]))) == [5, 11]


def test_gate_order_g2_before_g4():
    lam = np.full(40, 10.0)
    out = apply_gates(_sig([(10, 1), (12, -1)]), lam, frozenset({"G2", "G4"}))
    assert list(np.flatnonzero(out)) == [12]          # the up signal is removed by G2 before cooldown starts


def test_masked_days_never_signal():
    mask = np.zeros(40, bool)
    mask[3] = True
    s = np.zeros(40)
    s[3] = 10
    assert raw_signals(s, 2, mask).sum() == 0


def test_twelve_configurations():
    assert len(CONFIGS) == 12


# ---------- matching and calibration ----------

def test_match_tolerance_and_delay():
    a = np.zeros(100, np.int8)
    f = [Fault("drop", 20, 22, 0.5), Fault("drop", 60, 62, 0.5)]
    a[24] = -1      # e + 2 -> detected, delay 4
    a[65] = -1      # e + 3 -> not detected, false alert
    r = match(a, f, 0, 99)
    assert r["detected"] == [True, False] and r["delays"][0] == 4 and r["n_false"] == 1


def test_match_direction_aware_ignores_opposite_sign():
    a = np.zeros(100, np.int8)
    f = [Fault("shift_up", 20, 22, 4.0), Fault("drop", 60, 62, 0.25)]
    a[23] = -1      # recovery-edge drop alert inside the up-fault's window
    a[61] = -1      # same-direction alert for the drop
    r = match(a, f, 0, 99)
    assert r["detected"] == [True, True] and r["detected_dir"] == [False, True]


def test_calibrate_picks_smallest_feasible_k():
    rng = np.random.default_rng(5)
    scores = [rng.normal(0, 1, T) for _ in range(5)]
    lams = [np.full(T, 10.0)] * 5
    k, rate, ok = calibrate(scores, lams, NOMASK, CONFIGS["none"], 365, 729, budget=3.0)
    assert ok and rate <= 3.0
    assert 1.9 < k < 2.4                                                  # two-sided normal: ~2.17 for 3%


def test_sarima_one_step_ahead_has_no_lookahead():
    rng = np.random.default_rng(6)
    x = rng.poisson(20, T) + 5 * (DOW >= 5)
    fit = D.fit_sarima(x[:365])
    s1 = D.score_sarima(x, fit)
    x2 = x.copy()
    x2[900:] += 500
    s2 = D.score_sarima(x2, fit)
    assert np.allclose(s1[:900], s2[:900])
    assert s2[900] > 10                                                   # the jump itself is flagged


def test_cusum_known_answers():
    lam = np.full(20, 1.0)
    x = np.ones(20, int)
    x[5:12] = 0                                   # 7-day outage at lambda = 1
    up, dn = D.CusumScore(x, lam).statistics()    # no threshold: no reset
    # each zero adds 0*ln(1/2) - 1*(1/2 - 1) = 0.5 to the downward statistic
    assert dn[11] == pytest.approx(3.5)
    # at x = lambda = 1 the downward increment is ln(1/2) + 1/2, so the statistic shrinks by ln 2 - 1/2
    assert dn[12] == pytest.approx(3.5 - (np.log(2) - 0.5))
    u2, _ = D.CusumScore(np.array([2, 2]), np.array([1.0, 1.0])).statistics()
    assert u2[1] == pytest.approx(2 * (2 * np.log(2) - 1))


def test_cusum_resets_after_signal():
    lam = np.full(12, 1.0)
    x = np.zeros(12, int)                          # +0.5 per day on the downward side
    sig = D.CusumScore(x, lam).signals(1.5, np.zeros(12, bool))
    assert list(np.flatnonzero(sig)) == [2, 5, 8, 11] and (sig[sig != 0] == -1).all()


def test_cusum_detects_low_count_outage_better_than_single_day():
    rng = np.random.default_rng(8)
    x = rng.poisson(1.1, T)
    f = [Fault("outage", 900, 906, 0.0)]
    y = apply_faults(x, np.full(T, 1.1), f, rng)
    s, lam = D.all_scores(y, DOW)
    _, dn = s["cusum"].statistics()
    assert dn[906] > 2.5                          # run of seven zeros accumulates
    assert abs(s["poisson"][906]) < 1.0           # one zero on its own is unremarkable
