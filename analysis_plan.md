# Analysis plan v1.0. FROZEN 2026-12-05 (before any M4 run)

Purpose: fix every analysis choice before results exist (Blakely 2026; Lyu 2026). From here on, changes are allowed only as dated amendments at the bottom, each with a reason. The pilot (M3) used separate series and the "none" configuration only. Its numbers set fault magnitudes and are disclosed as design-stage information, not results.

## 1. Data arms

| Arm | Series | Role |
|---|---|---|
| M5-low | 200 item-store series, seeded stratified sample by category (seed 20261205), from the pool whose **window** mean is 0.5 to 5 units/day and whose every 365-day year averages ≥ 0.25/day | Primary (RQ1 to RQ3) |
| M5-high | 50 store-department aggregates with mean > 50 units/day (10 others are pilot-only) | Primary (RQ1, RQ2) |
| GA4 | Low-count and high-volume event × device × country segments, 92 days | Case study only. Thresholds taken from M5. No kill criteria. |

- **Window:** the last 1,095 days of each M5 series: days 0 to 364 warm-up (never scored), 365 to 729 clean calibration, 730 to 1094 test with planted faults.
- **Masking:** 24 to 26 December are excluded from fault placement and scoring.
- **M5 licence:** CC BY 4.0 as listed on Zenodo record 12636070. Raw data is not redistributed.

## 2. Planted faults (test period only)

- **Kinds:** spike, drop, shift up, shift down (28 days), outage (value set to 0), double firing (value x2).
- **Durations:** 1, 3, 7, 14 days. Outages last 1, 2, 3 or 7 days.
- **Magnitude:** symmetric on the log scale. Up factor is (1 + m), down factor is 1/(1 + m). **m = 3 for M5-low and m = 0.25 for M5-high**, chosen by the pre-declared pilot rule (median no-gate recall closest to 0.55 within [0.3, 0.8]; pilot medians 0.56 and 0.66).
- **Values:** decreases by binomial thinning; increases add Poisson(λ_t(factor − 1)) events; outage sets 0; double firing doubles the observed value.
- **Placement:** 4 faults per series per seed, non-overlapping, ≥ 21 days apart. **10 seeds.**

## 3. Detectors (each with one threshold k)

Shared expected value λ_t = level × weekday multiplier, where the level is the 28-day trailing mean of the deseasonalised series and the multiplier comes from the trailing 52 weeks (364 days). Only past data is used.

1. Rolling z-score (standard deviation floor 0.5)
2. SARIMA(1,1,1)(1,1,1,7), fitted once on the warm-up period, one-step-ahead residual band with fixed parameters
3. Poisson tail band
4. Negative-binomial tail band (dispersion from the trailing 56 days)
5. Shewhart c-chart, (x − λ)/√max(λ, 0.25)
6. Two-sided Poisson CUSUM designed for doubling or halving (δ = 2), resetting after each signal

## 4. Gates (value-based G1, G2; time-based G3, G4), applied in order G1 → G2 → G3 → G4

- **G1 minimum volume:** suppress if λ_t < 1.0
- **G2 direction:** drop-only
- **G3 opposite-direction check:** suppress if an emitted alert in the opposite direction occurred in the previous 6 days
- **G4 cooldown:** suppress if within 3 days of the last emitted alert
- **12 configurations:** none; G1; G2; G3; G4; all; all-G1; all-G2; all-G3; all-G4; value {G1, G2}; time {G3, G4}

## 5. Matching and metrics

- **Detection:** a fault [s, e] is detected if an emitted alert falls in [s, e + 2]. Delay is the first such day minus s.
- **False alert:** an emitted alert outside every [s, e + 2]. Each alert day is one alert.
- **Metrics:** recall, precision, alerts per 100 monitor-days, delay; reported per arm, per fault kind and per duration.

## 6. Budget calibration

For each arm × detector × configuration, choose the smallest k on the grid such that pooled false alerts on the clean calibration period are ≤ B per 100 monitor-days. **Recalibrate for every configuration.**

- **Budgets:** B = 3 (primary) and B = 1.
- **Grids:** 60 quantiles of |score| for score-based detectors; 80 geometric values in [0.5, 50] for CUSUM.
- **Report:** the achieved rate and feasibility for every cell.

## 7. Hypotheses, primary outcomes and kill criteria

- **Primary outcome:** recall at B = 3, by configuration, against "none" (paired by series and seed).
- **K1 (RQ1):** if no single gate raises recall at budget by ≥ 5 percentage points over "none" in either primary arm (95% CI excluding 0), report a null result on RQ1.
- **K2 (RQ2):** if the recall gain of {G3, G4} at budget is < 2x the gain of {G1, G2}, H1 ("time-based gates dominate") is rejected.
- **H3 (RQ3, informed by the pilot, stated before M4):** on M5-low downward faults (drop, shift down, outage), the Poisson CUSUM has higher recall at B = 3 than every single-day detector by ≥ 5 percentage points. Also reported: all six detectors with and without the full gate stack. Differences under 5 percentage points are reported as "no meaningful difference".
- **Frontiers** (alerts vs recall over the k grid) are secondary evidence for every configuration.

## 8. Statistics

- 95% bootstrap confidence intervals over series (2,000 resamples), with seeds averaged within series.
- Paired differences against "none"; Holm correction across the 11 contrasts per arm × detector.
- Seeds and grids are disclosed. Single pre-declared runs.

## 9. Reproducibility

- Tests: `tests/test_known_answers.py` (23 known-answer tests) must pass before M4.
- Every table and figure is generated by a script in `scripts/` from files in `results/`.
- Software versions are pinned at M4 start.

## Change log before freezing (v0.2 → v1.0, all made during M3 before any gate result was seen)

1. **Window** of 1,095 days with a warm-up year, so trailing estimates never start cold.
2. **Weekday window** of 364 days, not 365. A test found that 365 counts one weekday 53 times.
3. **SARIMA** fitted once on warm-up with fixed parameters, instead of a weekly refit. This avoids about 100 fits per series per seed; there is still no look-ahead (tested).
4. **Fault values** by thinning and added events, instead of a Poisson redraw, to keep each series' own noise.
5. **Symmetric magnitudes**, and level shifts fixed at 28 days.
6. **High-volume split** of 50 main + 10 pilot series, so pilot series are not reused.
7. **Low-count pool defined on the analysis window.** The first pilot found a "low-count" series averaging 0.04/day in its calibration year.
8. **Sixth detector, the Poisson CUSUM** (supervisor decision): single-day detectors had near-zero recall for low-count drops. The first version had no reset and was blinded by accumulated error on clean data (|S| > 5 on 68 to 348 of 365 clean days); fixed with the standard reset after each signal.
9. **Magnitudes** re-selected by the unchanged pilot rule after changes 7 and 8: low m = 3 (was 2 in the first pilot run), high m = 0.25 (was 0.1).

## Amendments after freezing

A1 (2026-12-05, **post-hoc, made after seeing M4 results**). Two analyses added; neither replaces a pre-registered outcome.
1. **Direction-aware matching as a sensitivity analysis.** The pre-registered rule credits any alert in [s, e + 2]. M4 showed that opposite-direction recovery-edge alerts are credited as detections (e.g. upward shifts "detected" 61.5 to 76.5% of the time under the drop-only gate). The sensitivity rule requires the alert's sign to equal the fault's direction. Thresholds and alerts are unchanged. Reported next to the primary results, labelled as post-hoc.
2. **Test-period false-alert rate** per configuration, to check whether the calibrated budget holds out of sample.

A2 (2026-12-05, user decision before running). **GA4 case study adapted to its 92-day history.** Descriptive only: no planted faults and no recall. Low-count (0.5 to 5/day) and high-volume (> 50/day) event × device × country segments active from the first week. The first 28 days are warm-up, and 24 to 26 December is masked. Weekday multipliers use the available trailing history, the CUSUM starts on day 28, and SARIMA is dropped. Thresholds are copied from the M5 calibration by regime. Alert-rate CIs come from a 7-day block bootstrap over days (seed 20261208). The Christmas to New Year fortnight (21 Dec to 3 Jan) is a calendar window, not chosen from the data.
