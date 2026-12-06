"""Static checks on paper/main.tex (no LaTeX compiler needed).

1. Every \\V{key} is defined in paper/generated/numbers.tex.
2. Every \\cite key exists in paper/refs.bib and appears as OK in paper/refs_fetch_log.md.
3. Lists every number typed directly in the text (outside \\V, \\cite, \\ref, \\label, file paths and
   comments), so a human can confirm each is a design constant or a quoted figure from a cited paper.
Exit code 1 if check 1 or 2 fails.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "paper"


def main() -> int:
    tex = (P / "main.tex").read_text(encoding="utf-8")
    nums = (P / "generated" / "numbers.tex").read_text(encoding="utf-8")
    defined = set(re.findall(r"\\csname v@(.+?)\\endcsname", nums))
    used = re.findall(r"\\V\{([^}]*)\}", tex)
    missing = sorted(set(used) - defined)
    print(f"[1] \\V keys used: {len(used)} ({len(set(used))} distinct); undefined: {len(missing)}")
    for m in missing:
        print("    UNDEFINED:", m)

    bib = (P / "refs.bib").read_text(encoding="utf-8")
    bibkeys = set(re.findall(r"@\w+\{([^,]+),", bib))
    log = (P / "refs_fetch_log.md").read_text(encoding="utf-8")
    okkeys = set(re.findall(r"^\| (\S+) \|.*\| OK", log, flags=re.M))
    cites = set(k.strip() for grp in re.findall(r"\\cite[tp]?\{([^}]*)\}", tex) for k in grp.split(","))
    bad = sorted(c for c in cites if c not in bibkeys or c not in okkeys)
    print(f"[2] cited keys: {len(cites)}; missing or unverified: {len(bad)}")
    for b in bad:
        print("    BAD CITE:", b)

    print("[3] numbers typed in the text (review: design constant, or quoted from a cited source?)")
    for i, line in enumerate(tex.splitlines(), 1):
        s = line.split("%")[0] if not line.lstrip().startswith("\\begin{table}") else ""
        s = re.sub(r"\\(V|cite[tp]?|ref|label|input|includegraphics|bibliography\w*|url|texttt)(\[[^]]*\])?\{[^}]*\}", " ", s)
        s = re.sub(r"\\[a-zA-Z]+", " ", s)
        found = re.findall(r"(?<![A-Za-z])\d[\d.,{}]*", s)
        found = [f for f in found if f.strip("{},.")]
        if found:
            print(f"    L{i}: {', '.join(found)}")
    return 1 if (missing or bad) else 0


if __name__ == "__main__":
    sys.exit(main())
