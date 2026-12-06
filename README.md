# Which gates matter?

Code, analysis plan and paper source for

> **Which gates matter? An empirical study of post-detection alert filtering for low-count business metrics**
> M Awais Akram and Mohammad Sufiyan Aasim, Bahria University, 2026.
> Preprint: [doi:10.5281/zenodo.24883781](https://doi.org/10.5281/zenodo.24883781) (Zenodo). arXiv: pending.

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24883781.svg)](https://doi.org/10.5281/zenodo.24883781)

Teams filter anomaly-detector alerts with simple rules ("gates"): a minimum-volume floor, a drop-only filter, an opposite-direction check and a cooldown. This repository measures which gates actually help when every detector threshold is **recalibrated to the same false-alert budget**. The study uses six detectors on 200 low-count and 50 high-volume daily sales series from the public M5 dataset, with planted faults, and adds a descriptive case study on Google's public GA4 sample.

Main findings (details and caveats in the paper):
- Only the **cooldown** raises recall meaningfully at a fixed budget; the **drop-only** filter costs the most.
- Gates act by moving the calibrated threshold. On low-count series, symmetric single-day detectors calibrated to a practical budget almost never flag a drop, while a **Poisson CUSUM** does.
- Crediting alerts regardless of direction hides most of the cost of the drop-only filter, so we report both matching rules.

## Reproduce

Requires Python 3.14 (the versions used are pinned in `requirements.txt`).

```bash
pip install -r requirements.txt
python -m pytest -q tests            # 24 known-answer tests
```

**Data (not redistributed).**
- **M5:** download `m5-forecasting-accuracy.zip` from Zenodo record [12636070](https://zenodo.org/records/12636070) (CC BY 4.0) into `data/raw/m5/`. The loader checks its SHA-256.
- **GA4** (case study only): run `python -m gates.data_ga4 --project YOUR_GCP_PROJECT` from `src/` with your own Google Cloud project. It runs one aggregate query on `bigquery-public-data.ga4_obfuscated_sample_ecommerce` and writes `data/interim/ga4_daily_counts.csv`. No raw event rows are saved. We found no explicit licence for this dataset, so this repository contains only the query and aggregate results.

**Experiments** (about 2 min for the main run on 4 workers; use `--workers 4` and `OPENBLAS_NUM_THREADS=1` if memory is tight):

```bash
python scripts/m4_run.py --workers 10        # main run -> results/m4/*.parquet, calibration.csv
python scripts/m4_analyze.py                 # tests, tables -> results/m4/summary.md
python scripts/m4_frontier.py --workers 10   # threshold sweep, ~3-4 min -> results/m4/frontier.csv
python scripts/m4_ga4_case.py                # GA4 case study (needs the GA4 aggregate file)
```

**Paper** (every number in the text is generated, never typed):

```bash
python scripts/m5_fetch_bib.py      # refs.bib from DOI / arXiv / CrossRef, with a verification log
python scripts/m5_paper_assets.py   # paper/generated/numbers.tex and tables
python scripts/m5_figures.py        # paper/figures/
python scripts/m5_check_tex.py      # every \V{...} number and citation resolves
cd paper && tectonic -X compile main.tex
```

## Layout

```
analysis_plan.md              analysis plan, frozen before the main run, with dated amendments
src/gates/                    data loading, series, faults, detectors, gates, matching, calibration
tests/test_known_answers.py   known-answer tests
scripts/                      experiments (m2_*, m3_pilot, m4_*) and paper builders (m5_*)
results/                      generated outputs: m2/ data profiles, m3/ pilot, m4/ main results
paper/                        main.tex, refs.bib, generated/ numbers and tables, figures/
refs/verified_references.md   how each reference was verified
M1-M4 *.md                    milestone notes written during the study (novelty check, data, pilot, results)
```

## Pre-registration

`analysis_plan.md` was frozen before the main run. Two later amendments are dated and labelled there: a direction-aware matching rule added as a post-hoc sensitivity analysis (A1), and the GA4 case-study adaptation (A2).

## Licence

Code: MIT (see `LICENSE`). Paper: CC BY 4.0. M5 data: CC BY 4.0, per its Zenodo record.

## Citation

```bibtex
@misc{akram2026gates,
  title  = {Which gates matter? An empirical study of post-detection alert filtering for low-count business metrics},
  author = {Akram, M Awais and Aasim, Mohammad Sufiyan},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.24883781},
  url       = {https://doi.org/10.5281/zenodo.24883781},
  note      = {Preprint}
}
```
