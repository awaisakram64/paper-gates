"""Build paper/refs.bib programmatically (no BibTeX written from memory).

- DOI known: BibTeX via doi.org content negotiation.
- arXiv only: metadata from the arXiv API, converted to a @misc entry.
- Neither: CrossRef bibliographic search by title; accepted only if the returned title matches
  (normalised similarity >= 0.9) and the first author's surname matches; then BibTeX via its DOI.
Every lookup and its outcome is written to paper/refs_fetch_log.md for the M6 citation check.
"""
from __future__ import annotations

import difflib
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper"
UA = {"User-Agent": "paper-gates-bib-fetch/0.1 (research script)"}

# key: (kind, value, expected first-author surname, expected title)
REFS = {
    # DOI entries are checked against CrossRef metadata for the DOI: title similarity >= 0.9 and first author.
    "hundman2018": ("doi", "10.1145/3219819.3219845", "Hundman",
                    "Detecting Spacecraft Anomalies Using LSTMs and Nonparametric Dynamic Thresholding"),
    "garg2021": ("doi", "10.1109/TNNLS.2021.3105827", "Garg",
                 "An Evaluation of Anomaly Detection and Diagnosis in Multivariate Time Series"),
    "heydari2026": ("doi", "10.1109/ACCESS.2026.3659034", "Heydari",
                    "Alarm-Budgeted Event-Level Evaluation of ICS Anomaly Detection: Lessons from SWaT and WADI"),
    # The DOI recorded in M1 (10.1145/3639477.3639735) resolves to a different paper; look up by title instead.
    "bhukar2024": ("search", None, "Bhukar", "Dynamic Alert Suppression Policy for Noise Reduction in AIOps"),
    "renz2023": ("arxiv", "2308.12925", "Renz", None),
    "yu2026": ("arxiv", "2601.14912", "Yu", None),
    "blakely2026": ("arxiv", "2610.38786", "Blakely", None),
    "lyu2026": ("arxiv", "2607.11969v1", "Lyu", None),
    "izadi2009": ("search", None, "Izadi", "A Framework for Optimal Design of Alarm Systems"),
    "adnan2011": ("search", None, "Adnan", "On expected detection delays for alarm systems with deadbands and delay-timers"),
    "gyasi2022": ("search", None, "Gyasi", "Design of serial alarm systems based on deadbands and delay timers for removing false alarms"),
    "rahimi2024": ("search", None, "Rahimi", "Optimizing Alarm Design: A Comparison of Delay-Timers, Counters, and Time-Deadbands"),
    "champ1987": ("search", None, "Champ", "Exact Results for Shewhart Control Charts With Supplementary Runs Rules"),
    "koutras2007": ("search", None, "Koutras", "Statistical Process Control using Shewhart Control Charts with Supplementary Runs Rules"),
    "antzoulakos2007": ("search", None, "Antzoulakos", "The Revised m-of-k Runs Rule"),
    "mamzeridou2023": ("search", None, "Mamzeridou", "A Combined Runs Rules Scheme for Monitoring General Inflated Poisson Processes"),
    "chen1993": ("search", None, "Chen", "Joint Estimation of Model Parameters and Outlier Effects in Time Series"),
    # standard method references for the detectors and data (new in M5; verified here, not in M1)
    "page1954": ("search", None, "Page", "Continuous Inspection Schemes"),
    "lucas1985": ("search", None, "Lucas", "Counted Data CUSUM's"),
    "makridakis2022": ("search", None, "Makridakis", "M5 accuracy competition: Results, findings, and conclusions"),
    "seabold2010": ("search", None, "Seabold", "Statsmodels: Econometric and Statistical Modeling with Python"),
}

# Not indexed by CrossRef (no DOI). Entered by hand from records confirmed in two independent sources
# on 2026-12-05: en.wikipedia.org/wiki/Holm%E2%80%93Bonferroni_method and
# bibbase.org/network/publication/holm-asimplesequentiallyrejectivemultipletestprocedure-1979
MANUAL = {
    "holm1979": ("@article{holm1979,\n  title = {A Simple Sequentially Rejective Multiple Test Procedure},\n"
                 "  author = {Holm, S.},\n  journal = {Scandinavian Journal of Statistics},\n  volume = {6},\n"
                 "  number = {2},\n  pages = {65--70},\n  year = {1979}\n}",
                 "manual entry; confirmed by Wikipedia and bibbase records (no DOI in CrossRef)"),
    # Documentation pages: fetched 2026-12-05 (HTTP 200; pages contain `keep_firing_for` / `repeat_interval`).
    "promrules": ("@misc{promrules,\n  title = {Alerting rules},\n  author = {{Prometheus Authors}},\n"
                  "  howpublished = {\\url{https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/}},\n"
                  "  year = {2026},\n  note = {Accessed 2026-12-05}\n}",
                  "documentation page, HTTP 200, contains `for` and `keep_firing_for`"),
    "promam": ("@misc{promam,\n  title = {Alertmanager configuration},\n  author = {{Prometheus Authors}},\n"
               "  howpublished = {\\url{https://prometheus.io/docs/alerting/latest/configuration/}},\n"
               "  year = {2026},\n  note = {Accessed 2026-12-05}\n}", "documentation page, HTTP 200, contains `repeat_interval`"),
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower().replace("’", "'")).strip()


def doi_bib(doi: str) -> str:
    r = requests.get(f"https://doi.org/{doi}", headers={**UA, "Accept": "application/x-bibtex"}, timeout=30)
    r.raise_for_status()
    return r.text.strip()


def rekey(bib: str, key: str) -> str:
    return re.sub(r"^\s*@(\w+)\{[^,]*,", lambda m: f"@{m.group(1)}{{{key},", bib, count=1)


def arxiv_bib(aid: str, key: str) -> tuple[str, str, str]:
    r = requests.get(f"https://export.arxiv.org/api/query?id_list={aid}", headers=UA, timeout=30)
    r.raise_for_status()
    ns = {"a": "http://www.w3.org/2005/Atom"}
    e = ET.fromstring(r.text).find("a:entry", ns)
    title = " ".join(e.find("a:title", ns).text.split())
    authors = [a.find("a:name", ns).text for a in e.findall("a:author", ns)]
    year = e.find("a:published", ns).text[:4]
    bib = (f"@misc{{{key},\n  title = {{{title}}},\n  author = {{{' and '.join(authors)}}},\n  year = {{{year}}},\n"
           f"  eprint = {{{aid}}},\n  archivePrefix = {{arXiv}},\n  url = {{https://arxiv.org/abs/{aid}}}\n}}")
    return bib, title, authors[0]


def crossref_search(title: str, surname: str) -> tuple[str | None, str]:
    r = requests.get("https://api.crossref.org/works", headers=UA, timeout=30,
                     params={"query.bibliographic": f"{title} {surname}", "rows": 5})
    r.raise_for_status()
    for it in r.json()["message"]["items"]:
        t = (it.get("title") or [""])[0]
        sim = difflib.SequenceMatcher(None, norm(t), norm(title)).ratio()
        fam = [a.get("family", "") for a in it.get("author", [])]
        if sim >= 0.9 and fam and norm(fam[0]) == norm(surname):
            return it["DOI"], f"matched '{t}' (sim {sim:.2f}), authors {', '.join(fam)}"
    return None, "no CrossRef match with title similarity >= 0.9 and matching first author"


def crossref_check(doi: str, title: str, surname: str) -> tuple[bool, str]:
    """Does the DOI's CrossRef record have the expected title and first author?"""
    r = requests.get(f"https://api.crossref.org/works/{doi}", headers=UA, timeout=30)
    r.raise_for_status()
    it = r.json()["message"]
    t = (it.get("title") or [""])[0]
    sim = difflib.SequenceMatcher(None, norm(t), norm(title)).ratio()
    fam = [a.get("family", "") for a in it.get("author", [])]
    ok = sim >= 0.9 and bool(fam) and norm(fam[0]) == norm(surname)
    return ok, f"record title '{t}' (sim {sim:.2f}), authors {', '.join(fam)}"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    bibs, log = [], ["# Bibliography fetch log (generated by scripts/m5_fetch_bib.py)", "",
                     "| key | method | outcome |", "|---|---|---|"]
    for key, (kind, val, surname, title) in REFS.items():
        try:
            if kind == "doi":
                ok, msg = crossref_check(val, title, surname)
                if ok:
                    bibs.append(rekey(doi_bib(val), key))
                    log.append(f"| {key} | DOI {val} | OK: {msg} |")
                else:
                    log.append(f"| {key} | DOI {val} | **MISMATCH**: {msg}. Not added. |")
            elif kind == "arxiv":
                b, t, a0 = arxiv_bib(val, key)
                ok = surname.lower() in a0.lower()
                log.append(f"| {key} | arXiv {val} | {'OK' if ok else 'CHECK'}: '{t}', first author {a0} |")
                bibs.append(b)
            else:
                doi, msg = crossref_search(title, surname)
                if doi:
                    bibs.append(rekey(doi_bib(doi), key))
                    log.append(f"| {key} | CrossRef search -> DOI {doi} | OK: {msg} |")
                else:
                    log.append(f"| {key} | CrossRef search | **NOT FOUND**: {msg}. Cite as [UNVERIFIED] or drop. |")
        except Exception as ex:  # network or parse failure is logged, never papered over
            log.append(f"| {key} | {kind} | **ERROR** {type(ex).__name__}: {ex} |")
        time.sleep(0.5)
    for key, (b, note) in MANUAL.items():
        bibs.append(b)
        log.append(f"| {key} | manual | OK: {note} |")
    text = "\n\n".join(bibs) + "\n"
    for a, b in (("&amp;", r"\&"), ("<i>", ""), ("</i>", ""), ("–", "--"), ("—", "---"), ("’", "'"), ("‘", "'")):
        text = text.replace(a, b)   # CrossRef markup and typographic characters -> plain LaTeX
    text = re.sub(r",\s*month=\w+", "", text)   # CrossRef month names are not BibTeX month macros
    text = re.sub(r",\s*ISSN=\{[^}]*\}", "", text)                       # not needed in a reference list
    text = re.sub(r",\s*url=\{http://dx\.doi\.org/[^}]*\}", "", text)      # duplicates the DOI field
    text = re.sub(r",\s*collection=\{[^}]*\}", "", text)
    # protect acronyms and proper names in titles from lowercasing by the bibliography style
    protect = {"Ics": "{ICS}", "Swat": "{SWaT}", "Wadi": "{WADI}", "LSTMs": "{LSTMs}", "AIOps": "{AIOps}",
               "CUSUM's": "{CUSUM}'s", "M5": "{M5}", "Shewhart": "{Shewhart}", "Poisson": "{Poisson}",
               "Python": "{Python}", "AlertGuardian": "{AlertGuardian}", "ICS": "{ICS}", "SWaT": "{SWaT}",
               "WADI": "{WADI}"}

    def _protect(m: re.Match) -> str:
        body = m.group(2)
        for w, r in protect.items():
            body = re.sub(rf"(?<![{{\w]){re.escape(w)}(?![\w}}])", lambda _: r, body)
        return m.group(1) + body + m.group(3)
    text = re.sub(r"(\btitle\s*=\s*\{)(.*?)(\}\s*,)", _protect, text)
    (OUT / "refs.bib").write_text(text, encoding="utf-8")
    (OUT / "refs_fetch_log.md").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))


if __name__ == "__main__":
    main()
