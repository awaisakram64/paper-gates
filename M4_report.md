# M4: Full experiments and results

Date: 2026-12-05. All numbers come from `results/m4/summary.md`, written by `scripts/m4_analyze.py` from the raw outputs of `scripts/m4_run.py` (`results/m4/*.parquet`, `calibration.csv`, `run_meta.json`).

## What ran

- **Data:** 200 low-count item-store series and 50 high-volume store-department series (M5). Pilot series excluded.
- **Faults:** 10 seeds × 4 faults per series.
- **Design:** 6 detectors × 12 gate configurations × 2 budgets, giving 1,440,000 fault outcomes and 360,000 series-seed cells.
- **Calibration:** thresholds recalibrated for every arm × detector × configuration × budget on the clean calibration year (288 cells).
- **Runtime:** 88 s on 10 workers. Python 3.14.3, numpy 2.5.4, pandas 3.0.5, scipy 1.18.1, statsmodels 0.15.0.
- **Reproducibility:** the run was executed twice, before and after the direction-aware column was added. The primary tables are identical between the two runs.
- **Tests:** 24 known-answer tests pass (one new test for the direction-aware matching rule).

## 1. Pre-registered results (analysis plan v1.0, B = 3)

| Question | Verdict | Evidence |
|---|---|---|
| **K1 / RQ1:** does any single gate add ≥ 5 pp recall? | **Passes, through G4 (cooldown) only** | High-volume: Poisson +9.6 [+7.0, +12.0], c-chart +8.7 [+6.2, +11.0], CUSUM +7.8 [+5.8, +10.0]. Low-count: Poisson +5.5 [+4.8, +6.1]. |
| **K2 / RQ2 (H1):** time-based gates gain ≥ 2× value-based gates | **Supported in 9 of 12 arm × detector cells** | Not supported for rolling z (both arms; time gain slightly negative) or SARIMA on high-volume (time gain −0.0 pp). |
| **H3 / RQ3:** CUSUM beats every single-day detector on low-count downward faults by ≥ 5 pp | **Supported, both without and with gates** | No gates: CUSUM 43.9% vs 9.9–21.6% (+22.3 to +34.0 pp, all CIs > 0). All gates: 45.4% vs 19.3–26.9% (+18.5 to +26.1 pp). |

**The value gates cost a lot of recall.**

- **G2 (drop-only)** is the most expensive gate. It lowers recall by 8.9 to 24.7 pp on low-count series and by 2.5 to 21.4 pp on high-volume series. The SARIMA high-volume CI includes 0.
- **G1 (minimum volume)** costs 2.4 to 10.3 pp on low-count series.

## 2. A problem with the pre-registered matching rule, and the sensitivity check

**The problem.** The plan counts a fault as detected if *any* alert falls in [s, e + 2]. In the fault-kind table this gives impossible-looking results. Under G2, which removes every upward alert, low-count upward shifts are still "detected" 61.5 to 76.5% of the time.

These hits are recovery-edge alerts in the opposite direction:

1. The fault inflates or deflates the trailing level.
2. When the fault ends, the next day or two look abnormal in the other direction.
3. That opposite alert lands inside the 2-day tolerance and is credited as a detection.

**The check.** I added a direction-aware rule as a **post-hoc sensitivity analysis, not pre-registered**. It is logged as Amendment A1 in `analysis_plan.md`. A detection now needs an alert with the fault's own direction. Thresholds and emitted alerts are unchanged; only the credit changes.

| Conclusion | Pre-registered rule | Direction-aware rule |
|---|---|---|
| K1, high-volume | passes (G4: Poisson +9.6, c-chart +8.7, CUSUM +7.8) | **still passes** (+8.2, +7.4, +6.9) |
| K1, low-count | passes narrowly (Poisson G4 +5.5) | **fails** (best is Poisson G4 +3.9 [+3.3, +4.5]) |
| H1 (K2) | 9 of 12 | **9 of 12** (same cells). On high-volume NB the time gain is +0.8 with a CI that includes 0; it counts only because the rule asks for a positive point estimate. |
| G2 cost, low-count | −8.9 to −24.7 pp | **−25.5 to −28.3 pp** for every detector |
| G2 cost, high-volume | −2.5 to −21.4 pp | **−19.9 to −28.4 pp** (SARIMA moves from −2.5 to −28.4) |
| H3 (no gates) | CUSUM 43.9 vs ≤ 21.6% | **CUSUM 42.7 vs ≤ 4.6%** (rolling z 0.1%, c-chart 0.2%) |
| H3 (all gates) | supported | supported (identical: with G2 on, every alert is downward) |

**What the check shows.** The direction-agnostic rule flatters the single-day detectors and hides most of the cost of G2. The direction of every main conclusion holds, but the low-count K1 pass does not survive the check. In the paper this should be stated plainly, not buried.

## 3. Why gates can *raise* recall: the recalibration mechanism

This is the central explanatory result, and it follows directly from recalibrating to the budget.

- **Gates change the threshold.** A gate that removes clean-period alerts lets calibration choose a lower threshold for the same budget.
- **Thresholds at B = 3, low-count** (`results/m4/calibration.csv`):

  | Detector | none | G4 | G2 | all |
  |---|---|---|---|---|
  | c-chart | 3.49 | 3.21 | 1.72 | 1.58 |
  | Poisson | 2.48 | 2.04 | 1.27 | 1.03 |

- **G4** removes repeat alerts on the same episode. The threshold drops a little, and more distinct faults are caught. That is the K1 gain.
- **G2** removes about half of all alerts, so the threshold falls a lot. Downward faults become *visible*, but every upward fault is lost.
- **The structural floor on low-count data.** The c-chart score of a zero day is −√λ. For λ between 0.5 and 5 that is at most 2.24 in size, below the no-gate threshold of 3.49. A symmetric single-day detector calibrated to B = 3 therefore **cannot flag a drop on a low-count series at all**. Its budget is spent entirely on upward noise. The direction-aware no-gate recall confirms this: c-chart 0.1–0.2% and rolling z 0.1–0.2% on drop, outage and shift-down.
- **What the CUSUM does differently.** It accumulates evidence over days, so it escapes this floor. That is H3.

This turns a "which gate is best" table into an explanation. It is also exactly the coupling that Heydari & Nyarko (2026) left as future work, because they evaluated at fixed thresholds.

## 4. Other findings to report

- **Some configurations are identical by construction. Report them once, not as separate findings.**
  - G1 never fires on high-volume series (λ is always above 1). So on high-volume, G1 = none, all = all-G1, value = G2 = all-G4, and time = all-G2.
  - G3 never fires once G2 is on, because no opposite-direction alerts remain. So all = all-G3 and value = all-G4 in both arms.
- **Delay.** With all gates on, low-count median delay rises from 1–2 days to 4–20 days (rolling z: 20). High-volume rises from 0 to 0–2 days.
- **Budget out of sample.** Test-period false alerts mostly stay near or below the calibrated budget (`results/m4/test_false_rate.csv`). Exceptions:
  - **High-volume SARIMA, no gates:** 4.98 per 100 days at B = 3. The likely cause is that parameters fitted in year 1 drift by year 3.
  - **Low-count G2:** up to 3.86, from downward after-effects of upward faults that fall outside the tolerance window.

  The paper should report both.
- **B = 1 (secondary).**
  - The G1 sign flips on low-count series: Poisson +2.5 [+1.5, +3.4], c-chart +2.3 [+1.1, +3.5]. At a tight budget, removing the noisiest near-zero series frees budget for the rest.
  - G4 gains remain positive but smaller.
  - No pre-registered test at B = 1.
- **Calibration edge cases.** Three CUSUM high-volume cells at B = 1 were infeasible: the clean rate could not get below 1.14–1.28 even at the top of the grid. Three CUSUM high-volume cells at B = 3 sit at the bottom of the grid, so the budget is not binding there. This matches the M3 pilot note that at counts in the hundreds the design shift δ, not k, sets the CUSUM alert rate.

## 5. Limitations surfaced by M4 (for the paper)

- Faults are synthetic. Increases are generated as added Poisson events on the clean expected value, which may favour count-based detectors. [TODO: state this in Limitations; consider a NB-noise fault variant as future work.]
- The matching rule changed the size of several effects (Section 2). Results depend on the tolerance window and on whether direction is required.
- The fixed-parameter SARIMA drifts across years (out-of-sample false alerts above budget).
- One dataset family (M5) for the benchmark arms. GA4 is still only a case study and has not been run yet.

## 6. Decision before M5

**Decided 2026-12-05 [user]: option A.** The pre-registered rule stays primary in the tables. The direction-aware results get equal space in Results. The text states that the low-count K1 pass does not survive the check, and the narrative is built on the recalibration mechanism.

**Which matching rule leads the paper?**

- **(A) Recommended:** keep the pre-registered rule as primary in the tables, and give the direction-aware sensitivity results equal space in the Results section. State in the text that the low-count K1 pass does not survive it, and build the narrative on the recalibration mechanism (Section 3). This is honest about the frozen plan, and reviewers will see the problem was caught and reported, not hidden.
- **(B)** Promote direction-aware matching to primary as an amendment. It is more meaningful, but changing the primary outcome after seeing results is exactly what pre-registration is meant to prevent.

**Secondary analyses (now done, see Section 7):**

- **Frontiers** (alerts vs recall over the k grid). I recommend producing them, because one frontier figure would show the recalibration mechanism directly.
- **The GA4 case study,** using M5-calibrated thresholds.

Both are cheap, about 2 minutes of compute each.

## 7. Secondary analyses (added 2026-12-05, after decision A)

### 7.1 Frontiers (plan section 6; pre-registered secondary evidence)

`scripts/m4_frontier.py` sweeps every third threshold of each calibration grid (every fourth for CUSUM): 2,520 points, 154 s. Output is `results/m4/frontier.csv`. Draft figures are `results/m4/figures/frontier_{arm}_{recall|recall_dir}.png/pdf`, produced by `scripts/m4_plot_frontier.py`.

**Check:** at the 105 calibrated thresholds that lie on the sub-grid, frontier recall and clean rates equal the main M4 run exactly (max difference 2e-16).

**What the curves show** (direction-aware figures):
- **The ranking holds across all alert rates,** not only at B = 1 and B = 3. G4 sits on or slightly above "none", and G2 and "all" sit far below. This holds for every detector in both arms, so the main result is not an artefact of the two chosen budgets.
- **High-volume Poisson and CUSUM** cannot reach low alert rates at all. Their curves start at about 1 to 2 false alerts per 100 days. This is the same budget-floor effect behind the infeasible CUSUM cells.
- **Low-count CUSUM** is the only detector whose no-gate curve sits clearly above the others at every alert rate. This is H3 seen across the whole range. [TODO: if the paper quotes recall at a given rate, add it to a script table rather than reading it off the figure.]

### 7.2 GA4 case study (descriptive; plan data table and Amendment A2)

`scripts/m4_ga4_case.py` writes `results/m4/ga4_case.md`, `ga4_case.csv` and `figures/ga4_daily_alerts.png/pdf`.
- **Segments:** 451 low-count and 61 high-volume event × device × country segments, active from the first week.
- **Scoring:** 61 scored days.
- **Thresholds:** copied unchanged from the M5 calibration. SARIMA was not run.
- **No faults are planted, so there is no recall.**

**What it shows:**
- **M5-calibrated thresholds do not transfer.** With no gates at B = 3, low-count GA4 segments get 4.3 to 12.9 alerts per 100 segment-days (target 3). High-volume segments get 2.1 to 30.2; the CUSUM is the worst at 30.2 [21.3, 43.5]. The practical message is that a budget has to be calibrated on the deployment's own history.
- **Gate effects depend on the data, not just on the gate.**
  - On low-count GA4, the drop-only gate *raises* the alert count for Poisson (12.9 to 15.8) and c-chart (9.0 to 15.6), because its M5-calibrated threshold is much lower and GA4 has many more downward deviations.
  - For rolling z, drop-only cuts alerts from 4.8 to 0.4, because almost none of its alerts are downward (share 0.00).
  - G4 cooldown lowers alert volume for every detector in both regimes (for example low-count Poisson 12.9 to 8.9; high-volume CUSUM 30.2 to 17.1).
- **The holiday season drives downward alerts.** The Christmas to New Year fortnight is 18% of scored days. Under drop-only it holds 28 to 32% of low-count alerts and 44 to 84% of high-volume alerts. These are real, unlabelled level shifts, so we cannot call them true or false alerts.

**For the paper:** one short case-study paragraph and one figure. No claims of detection quality on GA4.

## 8. Status

M4 is complete: primary analysis, post-hoc sensitivity (A1), frontiers, and the GA4 case study (A2). 24 known-answer tests pass. Waiting for review before M5 (LaTeX draft).
