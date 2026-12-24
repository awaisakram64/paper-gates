"""Create the replication ZIP without raw data, caches or unrelated files."""

from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]


def main():
    out = ROOT / "dist" / "replication_v2.zip"
    files = [
        ROOT / f
        for f in (
            "README.md",
            "REVISION.md",
            "LICENSE",
            "requirements.txt",
            "analysis_plan.md",
            ".gitignore",
            "dist/ARXIV_METADATA.md",
            "dist/arxiv_submission.zip",
        )
    ]
    for folder in ("src", "scripts", "tests", "paper", "results", "refs"):
        for f in (ROOT / folder).rglob("*"):
            if f.is_file() and f.suffix in {
                ".py",
                ".bib",
                ".pdf",
                ".tex",
                ".png",
                ".csv",
                ".md",
                ".parquet",
                ".json",
            }:
                files.append(f)
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        for f in sorted(files):
            z.write(f, f.relative_to(ROOT).as_posix())
    with ZipFile(out) as z:
        assert z.testzip() is None
        print(out, len(z.namelist()), "files")


if __name__ == "__main__":
    main()
