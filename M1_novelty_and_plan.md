# M1: Novelty check and plan

Date: 2026-12-04 · Status: awaiting supervisor review · Details: `refs/verified_references.md`

## Verdict: GO, conditional, with a reframed contribution

The idea is **not new as a set of components**. Every gate has an established literature in another community. What I could not find is a published study that ablates these gates one at a time on **seasonal, low-count business metrics** with planted faults (including tracking outages), reporting at a matched alert budget. That is the paper. It is an empirical study, not a new method, and it should not claim to be "first" beyond "to our knowledge, in this setting".

## 1. What already exists (verified)

| Gate in this study | Where it is already studied | Level read |
|---|---|---|
| Persistence / "n of m" (last-week check is a variant) | Alarm management: delay-timers, counters and generalized n-of-m timers with false alarm, missed alarm and detection-delay analysis (Izadi 2009; Adnan 2011, 2013; Gyasi 2022; Rahimi 2024). Statistical process control: supplementary runs rules and m-of-k rules, with exact run-length analysis (Champ and Woodall 1987; Koutras 2007; Antzoulakos 2007) | Abstract |
| Persistence in TSAD | Prometheus `for` clause; learned X-Y policy (Bhukar 2024); score smoothing (Renz 2023, full text: EMA improves AUPRC and "never harms", with a time-to-detection cost) | Docs; abstract; **full** |
| Pruning of flagged anomalies | Hundman 2018: pruning moved precision 48.9% to 87.5% for 4.8 points of recall, one gate, spacecraft data | **Full** |
| Cooldown / repeat suppression | Alertmanager `repeat_interval` (default 4 h); deadbands in alarm management | Docs; abstract |
| Direction / one-sided rules at low counts | Runs rule on the lower side for low-mean Poisson processes (Mamzeridou 2023) | Abstract |
| Alarm-budgeted, event-level evaluation | Heydari and Nyarko 2026 (ICS, with "sensitivity checks for common alarm post-processing choices"); Blakely 2026 | Abstract; **full** |
| Low-count TSAD | Renz 2023: forecasting-based scorers fall to near-random at low counts; Poisson-based SPC charts exist separately | **Full** |

## 2. What I did not find

- A study that ablates **minimum volume, direction, a recent-opposite-direction check and cooldown** on daily business metrics.
- A TSAD paper that compares **count-aware detectors (Poisson, negative-binomial bands, c-chart)** against Gaussian bands under planted faults on seasonal low-count series. Renz 2023 stops at forecasting-based scorers.
- Evidence about **tracking outages** (a metric dropping to zero for days) as a fault class in this literature.

These absences come from tool searches (alphaXiv, Consensus, web). They are not proof. Two papers could change the verdict and I could not read them in full (see §5).

## 3. Proposed contributions (honest wording)

- **C1.** A one-at-a-time and leave-one-out ablation of four gates, on matched alert budgets, across detector families and fault types, with confidence intervals over seeds.
- **C2.** A comparison of count-aware and Gaussian detectors on low-count seasonal series, with and without gates, bridging SPC count charts and TSAD evaluation.
- **C3.** A fault-duration sweep showing where a cooldown merges repeat alerts of one incident (saving alerts) and where it hides separate incidents (losing recall).

RQ4 (a pretrained model such as Chronos) is **out of scope for v1.** It needs a different pipeline and is covered by other work. Put it under "future work".

## 4. Changes I recommend to the plan (supervisor pushback)

1. **One-at-a-time at a fixed detector setting cannot answer RQ2.** Gates trade recall for fewer alerts, so any single operating point is incomplete. Make the primary result the **alerts-vs-recall curve** (sweep the detector sensitivity for each gate configuration) plus **recall at a declared alert budget**. Declare the budget and the analysis plan **before** running, and commit the plan (Blakely 2026, Lyu 2026).
2. **Add two group configurations.** The proposed set (none, each alone, all, all-minus-one) is 10 configurations. RQ2 compares time-based against value-based gates, so add "time-based only" and "value-based only". Total 12.
3. **Do not call the gates "industry practice" wholesale.** Persistence and a cooldown-like repeat control have documentation support (Prometheus, Alertmanager) and alarm-management support. For minimum volume, direction filters and an opposite-direction check against last week, I found no source. Call them candidate heuristics.
4. **Sweep fault duration.** Tracking outages of 1 to 3 days are not enough. A cooldown's apparent benefit depends on how long incidents last. Use 1, 3, 7 and 14 days, and spike, drop and level-shift shapes.
5. **Fix the alert-to-incident matching rule before any run.** An incident counts as detected if at least one alert falls in [start, end + tolerance]; record the tolerance and its effect. Without this, cooldown looks better than it is.
6. **92 days of one store in one holiday season is thin.** GA4-derived segments (event by country by device) are strongly correlated because they share one store, so use a day-level (cluster) bootstrap, not an independent-series bootstrap. Use **M5** as the second dataset (Renz 2023 precedent), and treat GA4 as the domain illustration.
7. **Kill criteria** (carried over from the grill, to be committed with the analysis plan): K1, the best single gate cuts alerts by under 10% at equal recall; K2, time-based gates are under 2x the best value-based gate. A null result is a paper (negative-result workshop version).
8. **Compute.** 6 detectors x 12 gate configurations x 5 fault types x 4 durations x 2 segment types x seeds is large only for SARIMA. Rolling z-score, Poisson, negative-binomial and c-chart are cheap. Fit SARIMA once per series per refit date (the band is linear in the multiplier). Estimate and measure in M2.

## 5. Go / no-go conditions

**GO** if all of these hold by the end of M2:

- **(a)** I read Heydari and Nyarko 2026 (open-access IEEE Access paper) in full. If it already ablates persistence or hold-off steps under an event-level alert budget, switch the headline to C2 and C3.
- **(b)** I read Bhukar et al. 2024 in full (DOI 10.1145/3639477.3639735).
- **(c)** The GA4 sample's terms for publishing derived results are checked. Until then, publish scripts and aggregates only, never raw rows.
- **(d)** The analysis plan and kill criteria are committed before any experiment runs.

**NO-GO triggers:** a published gate-by-gate ablation on metric time series with matched budgets; or M2 shows the usable GA4 segments are too sparse and M5 cannot substitute.

## 5b. Resolution (2026-12-05)

- **(a) Heydari and Nyarko 2026, read in full.** They fix a four-step post-processing recipe (dilation, merge gap, minimum length, cooldown) and test sensitivity over 81 and 256 parameter combinations. But they re-evaluate **fixed thresholds without recalibrating to the alert budget**, report dispersion and ranking stability rather than what each step contributes, work on 1 Hz industrial telemetry, and have no value-based gates. They name the recalibrated design as future work: "a coupled sensitivity study that recalibrates thresholds to enforce the budget for each evaluation setting." **That is our design. Condition (a) passes; the headline stays C1.** We cite them as the protocol we extend, and adopt three of their choices: budget in post-processed alert events, a duty-style guardrail (days under alert), and recalibration after any gate change.
- **(b) Bhukar et al. 2024:** full text still unread. Their method learns a suppression policy; it does not ablate fixed gates, per the abstract. Low risk. Cite as related work from the abstract only.
- **(c) GA4 terms:** still open. Publish scripts and aggregates only.
- **(d) Analysis plan:** to be committed in M2 before any experiment.
- **Supervisor approval of §4:** given 2026-12-05. **Employer permission:** confirmed by the researcher 2026-12-05.

**Decision: GO to M2.**

## 6. Open items for you

- **Read Heydari and Nyarko 2026 and Bhukar et al. 2024** and tell me what they ablate. I could not retrieve either in full.
- **Confirm the M5 route** (and Kaggle terms) or name another long public daily-count dataset.
- Approve the changes in §4, especially the alerts-vs-recall primary result and dropping RQ4.

I will not start M2 until you approve.
