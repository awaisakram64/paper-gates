# M2: Data pipeline and exploration (M5 and GA4)

## Part 2: GA4 (added 2026-12-05; numbers from `results/m2/ga4_summary.md`, written by `scripts/m2_explore_ga4.py`)

The researcher exported the query result from the BigQuery console into `data/interim/ga4_daily_counts.csv` (git-ignored): 56,471 aggregate rows, 92 days (2020-11-01 to 2021-01-31), 7 events, 109 countries. No raw event rows were saved.

1. **Low-count segments exist, but only at fine grain.** At event × country, 279 segments are low-count (median 1.53 events/day, zero share 0.58) and 233 are very sparse. At event × device × country, 636 are low-count (median 1.32/day, zero share 0.64). Event totals and event × device are almost all high-volume.
2. **The weekly pattern is the opposite of M5's, and stronger.** Event totals peak Tuesday and Wednesday (about 1.2x average) and drop at weekends (Sunday 0.50 to 0.74). Median weekly strength is 0.41 for event totals but 0.08 for low-count segments: the same "real but buried in noise" pattern as M5.
3. **This is the holiday season, so the background is not stationary.** Weekly purchases rise from 291 (week ending 8 Nov) to 865 (week ending 13 Dec) and fall to 164 (week ending 3 Jan). These are natural, unlabelled level shifts. Any detector run on these 92 days will alert on them, and under planted-fault evaluation those alerts count as false. This confirms GA4 should be a **case study, not a benchmark arm.**
4. **Sanity checks pass.** No day has sessions below 0.5x or above 2x its 7-day median, and on no day do purchases exceed checkouts.
5. **The history is too short for separate calibration.** With a 28-day warm-up, 64 days remain. Thresholds will be calibrated on M5 and applied unchanged to GA4.

# Part 1: M5

Date: 2026-12-05. Every number below comes from `results/m2/*.md`, written by `scripts/m2_explore_m5.py` and `scripts/m2_weekly_signal.py`.

## Data obtained

| Dataset | Source | Status |
|---|---|---|
| M5 Walmart daily unit sales | Zenodo record 12636070 (`m5-forecasting-accuracy.zip`, sha256 `0349ba38…12f5`) | Downloaded to `data/raw/` (git-ignored). The Zenodo record lists the licence as CC BY 4.0, but the creator is given as "Kaggle", so it is a re-upload; **the original Kaggle terms are still [UNVERIFIED]**. Precedent: Renz et al. 2023 used M5 with injected anomalies. |
| GA4 public e-commerce sample | `bigquery-public-data.ga4_obfuscated_sample_ecommerce` | **Pending:** needs your personal GCP project. Query written (`src/gates/data_ga4.py`): daily counts by event × device × country for 7 events; aggregates only, never raw rows. |

## M5 findings

1. **Scale.** 1,941 days (2011-01-29 to 2016-05-22). 30,490 item-store series; 70 store-department aggregates.
2. **Low-count pool exists and is large.** 15,846 item-store series have a mean of 0.5 to 5 units per day after their first sale. 14,623 of them have at least 730 active days. Median mean 1.11 units/day, median zero share 0.48, median 95th percentile of daily values 4. This matches the "0 to 5 per day" regime in RQ3. By category: FOODS 8,782, HOUSEHOLD 4,120, HOBBIES 1,721.
3. **High-volume pool.** 60 of the 70 store-department aggregates have a mean above 50 units/day (median 295), with almost no zeros (max zero share 0.011).
4. **Weekly seasonality is real but buried in count noise at low volume.** Pooled over the low-count pool, weekend days run about 20% above average (Sat 1.195, Sun 1.213, Thu 0.868), the same shape as the aggregates (Sat 1.191, Sun 1.171). Shuffled day labels give a flat profile (0.970 to 1.031). But per series, the weekly amplitude (0.570 median) is only modestly above the shuffled noise floor (0.344). **Consequence for the design:** a per-series SARIMA cannot reliably learn a weekly term from a 0-to-5 series. Count-aware detectors should take day-of-week multipliers from a long window or from a pool of related series. This is a methods choice we should state in the paper.
5. **Holiday closures.** On every 25 December (5 days) nearly all aggregates are near zero. These are real "drop to zero" events that are not faults. Mask these days from fault injection and scoring, or treat them as a known calendar effect.

## Proposed series selection for experiments (for your approval)

- **Low-count arm:** a seeded random sample of 200 series from the 14,623-series pool, stratified by category (proportional), last 730 days.
- **High-volume arm:** all 60 high-volume store-department aggregates, last 730 days.
- **GA4 arm (domain case):** event × device × country segments, once fetched. Only 92 days, so mostly descriptive; possibly one demonstration table. Classify each segment as low-count or high-volume using the same thresholds.
- **Unit of resampling for confidence intervals:** series within arm. For GA4, use a day-block bootstrap, because segments share one store.

## Questions for you

1. **GA4:** run `gcloud auth application-default login` with your personal account, then tell me the project ID. I will run a dry run first and report the bytes it would scan before any real query.
2. **M5 licence:** are you comfortable proceeding on the Zenodo CC BY 4.0 listing plus academic precedent, or should I look for the original Kaggle competition rules first?
3. Approve the series selection above, or change the sample sizes.
4. **Low-count seasonality:** for count-aware detectors, take day-of-week multipliers from (a) the series' own trailing 365 days, or (b) its department and store pool? (a) is simpler and needs no cross-series data; (b) is less noisy.

After GA4 is fetched and profiled, M2 is complete and I will commit `analysis_plan.md` (budgets, matching rule, kill criteria) before writing any M3 code.
