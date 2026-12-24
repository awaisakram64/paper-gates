"""M6: build the arXiv upload package and its metadata.

1. Compiles paper/main.tex with tectonic, keeping main.bbl (arXiv needs the .bbl; it is not rebuilt there).
2. Packages the required sources in a temporary ZIP: main.tex, main.bbl, generated/*.tex, the two figure PDFs.
3. Test-compiles the package from a clean copy and checks the page count.
4. Writes dist/arxiv_submission.zip and dist/ARXIV_METADATA.md (plain-text abstract with numbers resolved).
Usage: python scripts/m6_arxiv_package.py
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
DIST = ROOT / "dist"
FIGS = ["fig_frontier.pdf", "fig_ga4.pdf"]


def tectonic(src_dir: Path, out_dir: Path) -> str:
    r = subprocess.run(
        [
            "tectonic",
            "-X",
            "compile",
            "main.tex",
            "--keep-intermediates",
            "--keep-logs",
            "--outdir",
            str(out_dir),
        ],
        cwd=src_dir,
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise SystemExit(f"tectonic failed in {src_dir}:\n{r.stdout}\n{r.stderr}")
    return (out_dir / "main.log").read_text(encoding="utf-8", errors="ignore")


def plain_abstract(tex: str, numbers: str) -> str:
    vals = dict(
        re.findall(r"\\csname v@(.+?)\\endcsname\{(.*)\}$", numbers, flags=re.M)
    )
    a = tex.split("\\begin{abstract}")[1].split("\\end{abstract}")[0]
    a = re.sub(r"\\V\{([^}]*)\}", lambda m: vals[m.group(1)], a)
    for x, y in (
        ("$-$", "-"),
        ("\\pp{}", " pp"),
        ("\\pp", " pp"),
        ("\\%", "%"),
        ("~", " "),
    ):
        a = a.replace(x, y)
    a = re.sub(r"\\emph\{([^}]*)\}", r"\1", a)
    return " ".join(a.split())


def authors(tex):
    block = tex.split(r"\author{", 1)[1].split(r"\date", 1)[0]
    names = [part.strip().split("\\", 1)[0].strip() for part in block.split(r"\and ")]
    if len(names) != 2 or not all(names):
        raise ValueError("Check author formatting in main.tex")
    return ", ".join(names)


def main():
    DIST.mkdir(exist_ok=True)
    tex = (PAPER / "main.tex").read_text(encoding="utf-8")
    numbers = (PAPER / "generated/numbers.tex").read_text(encoding="utf-8")
    title = " ".join(re.search(r"\\title\{(.*?)\}\n", tex, flags=re.S).group(1).split())
    abstract = plain_abstract(tex, numbers)
    if "\\" in abstract or "$" in abstract or len(abstract) > 1920:
        raise ValueError("Check abstract formatting or length")
    zpath = DIST / "arxiv_submission.zip"
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        log = tectonic(PAPER, stage)
        used = sorted(set(re.findall(r"\\input\{(generated/[^}]+)\}", tex)))
        paths = ["main.tex", "refs.bib", *used, *["figures/" + f for f in FIGS]]
        with zipfile.ZipFile(stage / zpath.name, "w", zipfile.ZIP_DEFLATED) as z:
            for rel in paths:
                z.write(PAPER / rel, rel)
            z.write(stage / "main.bbl", "main.bbl")
        test = stage / "clean"
        with zipfile.ZipFile(stage / zpath.name) as z:
            z.extractall(test)
        log2 = tectonic(test, test)
        pages = re.search(r"Output written on main\.xdv \((\d+) pages", log2)
        warnings = [
            line
            for line in (log + "\n" + log2).splitlines()
            if "Warning" in line or "Overfull" in line or "undefined" in line
        ]
        if not pages or warnings:
            raise RuntimeError(f"Verify clean compilation {warnings}")
        n_bib = (test / "main.bbl").read_text(encoding="utf-8").count("\\bibitem")
        shutil.copyfile(test / "main.pdf", PAPER / "main.pdf")
        shutil.copyfile(stage / zpath.name, zpath)
    md = [
        "# arXiv submission metadata",
        "",
        f"**Title** {title}",
        "",
        f"**Authors** {authors(tex)}",
        "",
        f"## Abstract\n\n{abstract}",
        "",
        f"**Comments** {pages.group(1)} pages, {tex.count(chr(92) + 'begin{figure}')} figures, "
        f"{tex.count(chr(92) + 'begin{table}')} tables including appendices. "
        "Preprint at https://doi.org/10.5281/zenodo.25596419",
        "",
        "**Suggested categories** cs.LG with stat.AP cross-list",
        "",
        "**Proposed licence** CC BY 4.0",
        "",
        "**Upload** dist/arxiv_submission.zip. Tested locally with Tectonic only. Check the arXiv preview.",
        "",
        f"**References** {n_bib} in the clean build. No TeX warnings or overfull boxes.",
        "",
        "Confirm authorship, employer permission and acknowledgements before release.",
    ]
    (DIST / "ARXIV_METADATA.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
