# Revision record

24 December 2026 · Based on repository commit e8dd7ff and [Zenodo record 25491591](https://zenodo.org/records/25491591).

The [current Zenodo preprint](https://doi.org/10.5281/zenodo.25596419) matches paper/main.pdf. The paper cites the previous version in its reproducibility statement. The scripts use the original src/gates package path.

## Analysis changes

The historical plan is unchanged. Its first public commit included results, so this manuscript uses primary and post-hoc labels. No external registration is asserted. The primary recall estimates, fault draws and original K1 criterion remain intact.

| Output | How to read it |
|---|---|
| results/m4/calibration.csv | Achieved rates and feasibility by configuration. The high-volume CUSUM baseline exceeds the B=1 cap. The appendix flags the entire affected column. |
| results/m4/faults.parquet | Repeated outcome rows with a zero-based event order and number of emitted alerts in the matching window. |
| results/m4/fault_strata.csv | Pooled recall under both rules, alert counts within windows, alerts per window and median first-alert delay among detected events by arm, detector, configuration, budget, kind and duration. |
| results/m4/recall_gains.csv | Precision uses all emitted alerts. False alerts have no unique fault kind. The matched counts in the strata file reconcile to total alerts minus false alerts. |
| results/sensitivity/grid_sensitivity.csv | Primary and signed cooldown gains and series intervals for Poisson, c-chart and rolling z. Grid sizes refer to requested quantiles before deduplication. |
| results/sensitivity/store_bootstrap.csv | Repeatedly sample ten stores with replacement within each arm, reselecting thresholds on the fixed original quantile grid. Store multiplicities weight calibration and test series together. Seed 20261224, 2,000 draws. |
| results/sensitivity/injections.csv | One record per injected window. Join using arm, series, seed and order. Contains the series ID, inclusive dates, original and injected totals and an elementwise unchanged flag called same. |
| results/sensitivity/unchanged.csv | Counts and fractions unchanged per kind and duration. |
| results/sensitivity/downward_recall.csv | Low-count direction-aware no-gate per-series means, either retaining every downward injection or restricting to those changing observed values. |
| results/sensitivity/recovery.csv | Share of credited low-count upward shifts under G2 with first detection after the injected interval. Timing alone does not establish causation. |
| results/sensitivity/time_vs_value.csv | Both H1 rules and paired time-minus-value differences with intervals. The written inequality passes 12/12. Requiring a positive time gain gives 9/12 under either matching rule. |

The additional analyses are exploratory. The 600-quantile and store checks cover three detectors at B=3 for cooldown versus no gates. The store check changes the sampled stores and threshold selection while retaining the candidate grid and dates. Its intervals reflect the small number of stores. The GA4 analysis measures volume on unlabelled data.

## Inference

The paired series intervals still use 2,000 resamples with seed 20261207. The new two-sided sign-flip test uses 49,999 draws and the same seed under independent sign symmetry across series. Adding the observed statistic to the reference set bounds the minimum estimated probability at 0.00002. Holm adjustment covers 11 comparisons within each arm, detector, budget and rule. The columns legacy_bootstrap_tail and legacy_holm preserve the earlier estimates.

All primary-rule significance decisions were unchanged. Three direction-aware contrasts at B=1 lost statistical significance after recomputation. These were high-volume CUSUM for all-G2 and time, and low-count negative binomial for G3. They no longer meet the 0.05 cutoff. The main B=3 results are unaffected.

## Verification and scope

The revised main run reproduced all 1,440,000 original fault rows on their common columns, all 360,000 cell rows and the calibration CSV. The pilot and 2,520-point frontier were reproduced during review and carried forward. The GA4 case was rebuilt from the existing aggregate without a new billable query. The original analysis plan is preserved verbatim, including historical language and test counts. The revised tests include regression checks for calibration, sign flips, matched counts, gate order, store groups, H1 and package metadata.
