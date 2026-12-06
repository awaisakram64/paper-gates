# M6: Final checks and arXiv packaging

Date: 2026-12-06.

## Checks

| Check | Result |
|---|---|
| Full re-run from scratch (main run, analysis, frontier sweep, GA4 case study, paper assets, figures) | Every generated number and every table identical to the draft. The only change was the recorded wall-clock runtime, which is now generated together with the worker count (`meta.workers`). |
| Third run of the main experiment | All 1,440,000 fault outcomes identical to the previous run. |
| Known-answer tests | 24 of 24 pass. |
| Numbers in the text | 107 distinct generated `\V{}` keys, 0 undefined (`scripts/m5_check_tex.py`). Every number typed in the text was checked against the source code: window lengths, gate settings, grids, seeds, fault spacing and durations, arm definitions, the December mask and the test count. The 48.9 / 87.5 / 84.8 / 80.0% and 0.96 figures are quoted from papers read in full. |
| Citations | 24 bibliography entries, 23 cited, all verified (`paper/refs_fetch_log.md`). DOI entries are checked against CrossRef title and first author. This check caught a wrong DOI for Bhukar et al. 2024 that had been recorded in M1; it is now corrected. |
| GA4 terms | No licence for the data on Google's dataset page; the paper says so, and the repository releases only the query and aggregates. |
| Sensitive content | The repository contains no client or company names, no credentials, no raw data and no third-party PDFs (`data/`, `papers/` and `dist/` are git-ignored). |
| arXiv package | `dist/arxiv_submission.zip` contains `main.tex`, `main.bbl`, `refs.bib`, the inputs under `generated/` and the two figure PDFs. Extracted into an empty folder and compiled, it gives 15 pages with text identical to `paper/main.pdf`, 23 references and 0 warnings. The body is 8 pages. |

## Notes

- **Out-of-memory failure during the re-run.** One re-run with 10 workers failed because the machine was out of memory (about 1.5 GB free). Results do not depend on the worker count, so the published run uses 4 workers with single-threaded BLAS.
- **The paper is the reference for numbers.** `M4_report.md` was written before the paper's half-up rounding. A few direction-aware values in it differ by 0.1 from the paper; the paper's generated numbers are authoritative.
- **Compiler.** arXiv compiles with pdfLaTeX. The package was tested with tectonic, which uses the XeTeX engine. The sources are pure ASCII and use only standard packages.

## Submission (done by the authors on arxiv.org)

Metadata to paste is in `dist/ARXIV_METADATA.md`: title, authors, plain-text abstract, comments, categories (cs.LG primary, stat.AP cross-list) and licence (CC BY 4.0). arXiv usually requires an endorsement for a first submission to cs.LG.
