# Which gates matter?

**Paper and replication materials, 24 December 2026**

Muhammad Awais Akram and Muhammad Sufiyan Aasim, Bahria University, Pakistan

[Read the paper](paper/main.pdf) · [Revision notes](REVISION.md) · [Zenodo preprint](https://doi.org/10.5281/zenodo.25596419)

This study examines post-detection filters for daily business metrics. It uses 200 low-count and 50 high-volume M5 series and a descriptive GA4 case study.

The [original release](https://github.com/awaisakram64/paper-gates/tree/e8dd7ff) contains the initial paper and results. The milestone reports and run logs describe that release.

## Key results

* Cooldown gave the clearest gains on high-volume M5 series. For low-count Poisson the primary gain fell from 5.45 to 3.86 percentage points when we refined the threshold grid.
* Drop-only filtering hurt recall across mixed faults. For downward faults alone, it raised direction-aware low-count CUSUM recall from 42.7% to 56.7%.
* Sustained decreases were easier to detect than one-day drops. In 13.9% of low-count windows the injection left the observations unchanged.
* The original analysis plan and its two amendments are preserved in [analysis_plan.md](analysis_plan.md). The additional checks are exploratory.

## Build from the supplied results

Run commands from the repository root. Use Python 3.14.3 and Tectonic on PATH. The package builder compiles the supplied TeX, extracts and compiles the upload archive in a new directory, and updates the PDF and metadata. These commands need no M5 or GA4 download.

~~~sh
python -m pip install -r requirements.txt
python scripts/m5_check_tex.py
python scripts/m6_arxiv_package.py
python -m pytest -q tests
~~~

The manuscript is in paper/main.pdf. The upload files are dist/arxiv_submission.zip and dist/ARXIV_METADATA.md. The latter contains the suggested metadata and local build information. Only the source ZIP is for arXiv upload. To bundle the replication materials after building the paper, run `python scripts/package_replication.py`. This creates `dist/replication_v2.zip` with code and outputs.

## Repeat the experiments

By default, data files live under data/ here. Set GATES_DATA_DIR to an absolute directory containing raw/ and interim/ to reuse existing data. For example, to reuse a data directory one level above the repository in PowerShell, run the following commands.

~~~powershell
$env:GATES_DATA_DIR = (Resolve-Path ../data).Path
$env:OPENBLAS_NUM_THREADS = '1'
~~~

* M5 requires raw/m5/m5-forecasting-accuracy.zip from [Zenodo record 12636070](https://zenodo.org/records/12636070). The loader verifies the SHA-256 before parsing.
* The GA4 analysis uses interim/ga4_daily_counts.csv. To obtain it independently run the following optional command with a billing project. It writes daily aggregates and may incur BigQuery costs. The query is in src/gates/data_ga4.py.

~~~sh
python src/gates/data_ga4.py --project YOUR_GCP_PROJECT
~~~

The following commands overwrite derived files in this revision. The pilot is only needed to repeat magnitude selection. The frontier and GA4 results are included for use without rerunning those stages.

~~~sh
python scripts/m3_pilot.py
python scripts/m4_run.py --workers 3
python scripts/m4_analyze.py
python scripts/m4_sensitivity.py
python scripts/m4_frontier.py --workers 3
python scripts/m4_plot_frontier.py
python scripts/m2_explore_ga4.py
python scripts/m4_ga4_case.py
python scripts/m5_paper_assets.py
python scripts/m5_figures.py
python scripts/m5_check_tex.py
python scripts/m6_arxiv_package.py
python -m pytest -q tests
~~~

The compiled tables use the half-up rounding in scripts/m5_paper_assets.py. Some Markdown summaries use standard floating-point formatting. Bibliography entries are bundled. The optional online refresh in scripts/m5_fetch_bib.py may change external metadata.

## Data and citation

Code is MIT licensed. The paper is CC BY 4.0. The M5 source record lists CC BY 4.0. Raw M5 and GA4 source files are excluded. Cite the preprint as follows.

~~~bibtex
@misc{akram2026gates,
  title = {Which gates matter? An empirical study of post-detection alert filtering for low-count business metrics},
  author = {Akram, Muhammad Awais and Aasim, Muhammad Sufiyan},
  year = {2026},
  publisher = {Zenodo},
  doi = {10.5281/zenodo.25596419},
  url = {https://doi.org/10.5281/zenodo.25596419},
  note = {Preprint}
}
~~~
