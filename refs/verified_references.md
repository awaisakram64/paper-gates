# Verified references (M1, 2026-12-04)

Verification levels: **FULL** = full text read; **ABS** = abstract and bibliographic record only; **1-SRC** = found in one index only (do not cite until a second source is found); **DOCS** = official documentation page fetched.
Every entry below was returned by a search or fetch tool during M1. Nothing is from memory.

## A. Post-detection gating in time-series anomaly detection

| Ref | Details | Level | Used for |
|---|---|---|---|
| Hundman et al. 2018 | K. Hundman, V. Constantinou, C. Laporte, I. Colwell, T. Soderstrom. *Detecting Spacecraft Anomalies Using LSTMs and Nonparametric Dynamic Thresholding.* KDD 2018. DOI 10.1145/3219819.3219845. arXiv:1802.04431 | FULL | Pruning gate: precision 48.9% to 87.5%, recall 84.8% to 80.0% (Table 2) |
| Renz et al. 2023 | P. Renz, K. Cutajar, N. Twomey, G. K. C. Cheung, H. Xie. *Low-count Time Series Anomaly Detection.* IEEE MLSP 2023. arXiv:2308.12925 | FULL | Low-count benchmark; forecasting scorers degrade to near-random at low counts; EMA smoothing of anomaly scores improves AUPRC and "never harms"; M5 sample of 55 series with injected drops |
| Garg et al. 2021 | A. Garg, W. Zhang, J. Samaran, R. Savitha, C.-S. Foo. *An Evaluation of Anomaly Detection and Diagnosis in Multivariate Time Series.* IEEE TNNLS 2021. DOI 10.1109/TNNLS.2021.3105827. arXiv:2109.11428 | FULL | Model / scoring / threshold decomposition; point-adjusted F1 gives 0.96 to a random detector |
| Yu et al. 2026 | G. Yu, G. Mai, R. Wang, R. Li, P. Chen, L. Pan, R. Xu. *AlertGuardian: Intelligent Alert Life-Cycle Management for Large-scale Cloud Systems.* arXiv:2601.14912 (preprint) | FULL | Alert-stream denoising; baselines include window-based suppression; time-based rules had the lowest SRE acceptance (7.5 to 14.0%, Table IV) |
| Bhukar et al. 2024 | K. Bhukar, H. Kumar, R. Mahindru, R. Arora, S. Nagar, P. Aggarwal, A. Paradkar. *Dynamic Alert Suppression Policy for Noise Reduction in AIOps.* ICSE-SEIP 2024. DOI 10.1145/3639477.3639752 (corrected 2026-12-06; the DOI first recorded here, 10.1145/3639477.3639735, belongs to a different paper) | ABS | Learns an X-Y (event count within duration) suppression policy from alert history. **Full text not read.** Note: the conference page links an arXiv "pre-print" (2312.13462) that is a different, unrelated paper. Do not use that link. |
| Heydari and Nyarko 2026 | V. Heydari, K. Nyarko. *Alarm-Budgeted Event-Level Evaluation of ICS Anomaly Detection: Lessons from SWaT and WADI.* IEEE Access 14 (2026), p. 17588 onward. DOI 10.1109/ACCESS.2026.3659034. Local copy: `papers/` (not for redistribution) | FULL (2026-12-05) | Closest protocol. Fixed post-processing recipe: dilation, merge gap, minimum length, cooldown, default (2, 5, 2, 10) s at 1 Hz. Budget in post-processed alarm events/hour (0.1, 0.2, 0.5) with a duty cap of 0.25. Sensitivity: 81-point local grid and 256-point global grid, **re-evaluated at fixed thresholds without recalibrating to the budget**, summarized as dispersion and ranking stability, not per-step attribution. Finding: Miss is more robust to post-processing than detection delay. They list "a coupled sensitivity study that recalibrates thresholds to enforce the budget for each evaluation setting" as future work. Industrial control systems, 1 Hz, multivariate; no value-based gates (minimum volume, direction). |
| Blakely 2026 | B. Blakely. *Adversarial Process Disturbances at a Deployable Alarm Budget.* arXiv:2610.38786 (preprint) | FULL | Declare the false-alarm budget before seeing results; read operating points as a staircase |
| Lyu 2026 | Z. Lyu. *Did We Actually Fix It? An Independent Adversarial Stress-Test of Post-Point-Adjustment Evaluation Metrics for Time-Series Anomaly Detection.* arXiv:2607.11969v1 (preprint) | FULL | Prefer PR-based metrics; disclose the number of seeds N |

## B. Alarm management (process industries): delay timers, deadbands, n-of-m

All ABS (Consensus records). Not yet read in full.

| Ref | Details |
|---|---|
| Izadi et al. 2009 | I. Izadi et al. *A Framework for Optimal Design of Alarm Systems.* IFAC Proceedings Volumes 2009. Filtering, delay and deadband and their effect on accuracy and detection delay |
| Adnan et al. 2011 | N. A. Adnan et al. *On expected detection delays for alarm systems with deadbands and delay-timers.* Journal of Process Control 2011. Markov-process detection delays; trade-off of delay, false alarm rate and missed alarm rate |
| Adnan 2013 | N. A. Adnan. *Performance Assessment and Systematic Design of Industrial Alarm Systems.* PhD thesis, University of Alberta, 2013. Generalized delay-timer (n1 out of n samples) |
| Gyasi et al. 2022 | P. Gyasi et al. *Design of serial alarm systems based on deadbands and delay timers for removing false alarms.* Process Safety and Environmental Protection 2022 |
| Rahimi et al. 2024 | Y. Rahimi et al. *Optimizing Alarm Design: A Comparison of Delay-Timers, Counters, and Time-Deadbands.* IEEE IECON ONCON 2024 |

## C. Statistical process control: runs rules and count charts

All ABS (Consensus records). Not yet read in full.

| Ref | Details |
|---|---|
| Champ and Woodall 1987 | C. W. Champ et al. *Exact Results for Shewhart Control Charts With Supplementary Runs Rules.* Technometrics 1987. Second author [TODO: confirm from the record] |
| Koutras et al. 2007 | M. V. Koutras et al. *Statistical Process Control using Shewhart Control Charts with Supplementary Runs Rules.* Methodology and Computing in Applied Probability 2007. Review |
| Antzoulakos and Rakitzis 2007 | D. L. Antzoulakos et al. *The Revised m-of-k Runs Rule.* Quality Engineering 2007. [TODO: confirm full author list] |
| Mamzeridou et al. 2023 | E. Mamzeridou et al. *A Combined Runs Rules Scheme for Monitoring General Inflated Poisson Processes.* Mathematics 2023. Runs rule on the lower side because attribute charts at very low means have no lower limit |

## D. Outlier masking

| Ref | Details | Level |
|---|---|---|
| Chen and Liu 1993 | Chung Chen, Lon-Mu Liu. *Joint Estimation of Model Parameters and Outlier Effects in Time Series.* Journal of the American Statistical Association 88(421): 284 to 297, March 1993 | ABS; authors and volume confirmed by Consensus and a web search |

## E. Platform documentation (for the "industry practice" claim)

| Source | What it supports | Level |
|---|---|---|
| Prometheus alerting rules, `for` and `keep_firing_for` clauses | `for` holds an alert in a pending state for a duration before it fires (persistence); `keep_firing_for` keeps it firing after the condition clears (anti-flapping) | DOCS |
| Prometheus Alertmanager configuration, `repeat_interval` | Notifications are not repeated until the interval passes (default 4 h): a cooldown-like control | DOCS |

For minimum-volume floors and direction filters, and for an "opposite-direction check against last week", **no source was found.** Do not describe these three as standard industry practice. Describe them as candidate heuristics.

## F. Data

| Source | Status |
|---|---|
| GA4 obfuscated e-commerce sample, `bigquery-public-data.ga4_obfuscated_sample_ecommerce` | Google's page: three months, 2020-11-01 to 2021-01-31, Google Merchandise Store, obfuscated, "somewhat limited internal consistency". **Terms of use for publishing derived results: not found. [UNVERIFIED].** Publish scripts and aggregated results only, not raw rows. Re-checked 2026-12-06: the dataset page (developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) states no licence for the data; its CC BY 4.0 footer covers the page text only. Decision [user]: release only the query and aggregate results; the paper says no explicit licence was found. |
| M5 Forecasting (Walmart daily unit sales) | A search summary of the Zenodo record states CC BY 4.0. Kaggle terms: **[UNVERIFIED]**. Renz et al. 2023 used a 55-series M5 sample with injected anomalies, so reuse is precedent |
