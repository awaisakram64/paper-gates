"""Regression checks for the revised calibration, paired tests and submission."""

from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from gates.data_m5 import verify_archive
from gates.evaluate import calibrate, match, select_index
from gates.faults import Fault
from gates.gating import apply_gates, CONFIGS
from m4_analyze import h1_rules, holm, sign_flip_p
from m4_sensitivity import store_draws, thresholds
from m6_arxiv_package import authors, plain_abstract


def test_corrupt_archive_rejected(tmp_path):
    archive = tmp_path / "m5.zip"
    archive.write_bytes(b"not the M5 data")
    with pytest.raises(ValueError, match="SHA-256"):
        verify_archive(archive)


@pytest.mark.parametrize(
    "rates, answer",
    [
        ([4, 3, 5, 2], (1, True)),
        ([2, 1], (0, True)),
        ([5, 4], (1, False)),
    ],
)
def test_production_selector(rates, answer):
    assert select_index(rates, 3) == answer


def test_infeasible_grid_uses_last_candidate():
    k, r, ok = calibrate(
        [np.ones(20)], [np.ones(20)], np.zeros(20, bool), CONFIGS["none"], 0, 19, 3
    )
    assert (k, r, ok) == (1, 100, False)


def test_direction_filter_changes_cooldown_history():
    signals = np.array([1, -1])
    lam = np.ones(2)
    assert apply_gates(signals, lam, CONFIGS["G4"]).tolist() == [1, 0]
    assert apply_gates(signals, lam, CONFIGS["all"]).tolist() == [0, -1]


def test_window_volume_and_recovery():
    result = match(np.array([1, 0, -1, -1, 0, -1]), [Fault("shift_up", 1, 2, 4)], 0, 5)
    assert result["window_alerts"] == [2]
    assert result["n_false"] == 2 and result["delays"] == [1]
    assert result["detected_dir"] == [False]


def test_null_draws_corrected_and_symmetric():
    assert sign_flip_p([0, 0, 0]) == sign_flip_p([1, -1]) == 1
    assert sign_flip_p([1, 1], draws=49999) == pytest.approx(0.5, abs=0.015)
    assert sign_flip_p(np.ones(200)) == sign_flip_p(-np.ones(200)) == 1 / 50000
    assert holm([0.1, 0.01, 0.04]) == pytest.approx([0.1, 0.03, 0.08])


def test_h1_inequality_is_distinct_from_positive_gain():
    assert h1_rules(-0.01, -0.04) == (True, False)
    assert h1_rules(0.02, 0.01) == (True, True)
    assert h1_rules(0.01, 0.02) == (False, False)


def test_store_resampling_preserves_clusters():
    n, w = store_draws(["FOODS_3_123_CA_1_evaluation", "CA_1_FOODS_2", "WI_3_FOODS_1"])
    assert n == 2
    np.testing.assert_array_equal(w[:, 0], w[:, 1])
    assert (w[:, 0] + w[:, 2] == 2).all()


def test_independent_grid_matches_production():
    scores = np.random.default_rng(78).normal(size=(4, 1095))
    mask = np.zeros(1095, bool)
    mask[470:476] = True
    picked = {}
    for cfg, k, r in thresholds(scores, mask, 60, np.ones((1, 4), int), picked):
        actual = calibrate(
            scores, np.ones_like(scores), mask, CONFIGS[cfg], 365, 729, 3
        )
        assert actual == pytest.approx((k, r, True))
        assert picked[cfg][0] == k


def test_generated_significance_and_events():
    base = ROOT / "results" / "m4"
    for file in ["recall_gains", "recall_gains_direction_aware"]:
        g = pd.read_csv(base / (file + ".csv"))
        q = g[g.config != "none"]
        assert len(q) == 264 and q.p.between(1 / 50000, 1).all()
        assert (q.p_holm >= q.p).all()
    events = pd.read_csv(ROOT / "results" / "sensitivity" / "injections.csv")
    assert not events.duplicated(["arm", "series", "seed", "order"]).any()
    assert len(events) == 10000 and events.same.sum() == 1110
    assert (events.same == (events.original_total == events.injected_total)).all()
    assert pd.read_csv(base / "fault_strata.csv").windows.sum() == 1440000


def test_metadata_and_source():
    tex = (ROOT / "paper" / "main.tex").read_text(encoding="utf8")
    names = authors(tex)
    assert names == "Muhammad Awais Akram, Muhammad Sufiyan Aasim"
    assert "sufiyanaasim@outlook.com" in tex
    abstract = plain_abstract(
        tex, (ROOT / "paper" / "generated" / "numbers.tex").read_text(encoding="utf8")
    )
    assert "\\" not in abstract and "42.7%" in abstract
    if (ROOT / "dist" / "arxiv_submission.zip").exists():
        md = (ROOT / "dist" / "ARXIV_METADATA.md").read_text(encoding="utf8")
        assert names in md and abstract in md
        with zipfile.ZipFile(ROOT / "dist" / "arxiv_submission.zip") as z:
            assert "main.bbl" in z.namelist()
            for f in set(z.namelist()) - {"main.bbl"}:
                assert z.read(f) == (ROOT / "paper" / f).read_bytes()
