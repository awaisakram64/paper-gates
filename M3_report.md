# M3: Faults, detectors, gates, metrics, tests, and the magnitude pilot

Date: 2026-12-05. Numbers come from `results/m3/pilot_summary.md` and `results/m3/pilot_faults.csv`, written by `scripts/m3_pilot.py`.

## Built

| Module | Contents |
|---|---|
| `src/gates/series.py` | Seeded arm construction: 200 low-count series stratified by category, plus 10 pilot series drawn separately; 50 + 10 high-volume aggregates. Window of 1,095 days: 365 warm-up, 365 clean calibration, 365 test. 24 to 26 December masked. |
| `src/gates/faults.py` | Six fault kinds: spike, drop, shift up/down (28 days), outage, double firing. Durations 1, 3, 7, 14 (outages 1, 2, 3, 7). 4 per series per seed, ≥21 days apart, avoiding masked days. Integer value rules: thinning for decreases, added Poisson events for increases. |
| `src/gates/detectors.py` | Rolling z-score, SARIMA one-step residual band, Poisson band, negative-binomial band, c-chart. All use only past data. Shared expected value from a 28-day level and 52-week day-of-week multipliers. |
| `src/gates/gating.py` | G1 minimum volume (1.0/day), G2 drop-only, G3 opposite-direction check (6 days), G4 cooldown (3 days), in fixed order; 12 configurations. |
| `src/gates/evaluate.py` | Matching (tolerance end + 2 days), metrics, pooled budget calibration (smallest k with clean false alerts ≤ B per 100 monitor-days). |
| `tests/test_known_answers.py` | **20 tests, all passing.** They cover fault rules and placement, score formulas against scipy, no look-ahead for all detectors including SARIMA, gate semantics and order, the tolerance rule, and calibration recovering the known two-sided normal threshold. |

One bug found by a test and fixed: a 365-day weekday window counts one weekday 53 times and biases the multipliers. Changed to 364 days (52 full weeks).

## Pilot (configuration "none" only; pilot series are excluded from M4)

- **Calibration works.** Every detector in both arms reached the budget (achieved 2.68 to 2.96 false alerts per 100 monitor-days at B = 3).
- **Poisson is badly misspecified at high volume.** Its calibrated threshold on the high-volume arm is k = 20.5 (−log10 tail probability), against 2.0 on low-count. Overdispersed sales make Poisson tails far too thin, so the band must be pushed very wide. This is expected and will be reported.
- **Selected magnitudes (pre-declared rule):** low-count m = 2 (median no-gate recall 0.53); high-volume m = 0.1 (0.41; the runner-up 0.25 gives 0.69, slightly further from 0.55).

## The finding that needs your decision

On low-count series, **daily detectors almost cannot see decreases, at any magnitude:**

| low-count, no gates | 1 day | 3 days | 7 days | 14 days |
|---|---|---|---|---|
| outage (value 0) | 0.12 | 0.09 | 0.19 | n/a |
| drop | 0.07 | 0.07 | 0.17 | 0.21 |
| spike | 0.30 | 0.51 | 0.60 | 0.68 |

A single zero is ordinary when the mean is about 1 per day: a Poisson with mean 1.1 is zero about a third of the time. So a one-day test has no power; only a run of zeros is informative. This matches Renz et al. 2023, who found forecasting scorers near random at low counts and fixed it by smoothing scores over time.

It matters for the paper in two ways:

1. **All four gates only remove alerts.** None of them can recover a missed drop. On low-count series, G2 (drop-only) will therefore cut nearly all alerts *and* nearly all recall.
2. **RQ3 is currently missing the standard statistical process control answer.** For small, sustained shifts in count data, that answer is an accumulating chart: a Poisson CUSUM (or an EWMA of scores, as in Renz 2023).

**Recommendation:** before freezing, add a sixth detector, a **two-sided Poisson CUSUM** on the same expected value, calibrated to the same budget. RQ3 then compares single-day count bands against an accumulating count chart, which is the comparison a statistician reviewer will ask for. Cost: one more detector, a few seconds per series. Without it, the low-count results risk reducing to "nothing detects drops", which is true but incomplete.

## Pre-freeze design changes made in M3 (to be recorded as plan v0.3)

1. Window extended to 1,095 days (365 warm-up so trailing estimates never start cold); pool requires activity across the full window.
2. Day-of-week window: 364 days, not 365 (test-found bias).
3. SARIMA: fitted once on the warm-up period, then run forward with fixed parameters, instead of a weekly refit. Weekly refits would mean about 100 fits per series per seed. With fixed parameters there is still no look-ahead (tested), and calibration and test use the same model.
4. Fault values: thinning for decreases and added Poisson events for increases, replacing "Poisson redraw of λ × factor". This keeps each series' own noise and is exact for Poisson data.
5. Magnitude is symmetric on the log scale (up ×(1 + m), down ×1/(1 + m)). Level shifts last 28 days.
6. High-volume arm: 50 main and 10 pilot series (the plan said all 60, but pilot series must not be reused).

## Update after the supervisor decisions (2026-12-05)

- **Poisson CUSUM added** (supervisor decision). A first version without reset was blinded by accumulated error on clean data (|S| > 5 on 68 to 348 of 365 clean days in 5 pilot series). Fixed with the standard reset after each signal. **23 known-answer tests pass.**
- **Low-count pool redefined on the analysis window**, after the first pilot found a selected series averaging 0.04/day in its calibration year.
- **Final pilot** (unchanged pre-declared rule): **low m = 3, high m = 0.25.**
- **Design-stage signal, which motivated H3 in the frozen plan.** On low-count downward faults at m = 3, the CUSUM's no-gate recall was 0.34 (drop), 0.85 (shift down) and 0.27 (outage). The best single-day detector reached 0.13, 0.52 and 0.11. On 7-day outages: CUSUM 0.63 against at most 0.05. These are 10 pilot series and are not results. M4 tests H3 on the 200 held-out series.
- **CUSUM on high-volume series:** its calibrated k sits at the bottom of the grid (0.5; achieved 2.21 < 3). At counts in the hundreds, the log-likelihood increments are so large that the design shift δ = 2, not k, sets its alert rate. To be reported as a property of a Poisson CUSUM on overdispersed high-volume data.
- **Analysis plan frozen as v1.0** (`analysis_plan.md`), with a full change log.
