"""Generate every number and table used in the paper from results/ (M5). Nothing in paper/ is typed by hand.

Writes:
  paper/generated/numbers.tex   \\V{key} lookups, e.g. \\V{pre.low.poisson.G4.B3.gain} -> +5.5
  paper/generated/tab_gates.tex main table: recall gains at B = 3, both matching rules
  paper/generated/tab_h3.tex    CUSUM vs single-day detectors on low-count downward faults
  paper/generated/tab_ga4.tex   GA4 alert rates with M5 thresholds
  paper/generated/tab_full_*.tex appendix tables with 95% CIs
Usage: python scripts/m5_paper_assets.py
"""

from __future__ import annotations

import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from m4_analyze import DOWN, SINGLE_DAY, boot, per_series, h1_rules  # noqa: E402

M4 = ROOT / "results" / "m4"
GEN = ROOT / "paper" / "generated"
DETS = ["rolling_z", "sarima", "poisson", "negbin", "c_chart", "cusum"]
DET_TEX = {
    "rolling_z": "Rolling $z$",
    "sarima": "SARIMA",
    "poisson": "Poisson",
    "negbin": "Neg.\\ bin.",
    "c_chart": "$c$-chart",
    "cusum": "CUSUM",
}
ARM = {"low_main": "low", "high_main": "high"}
CFG_TEX = {
    "none": "none",
    "G1": "G1 min.\\ volume",
    "G2": "G2 drop-only",
    "G3": "G3 opposite dir.",
    "G4": "G4 cooldown",
    "value": "value \\{G1,G2\\}",
    "time": "time \\{G3,G4\\}",
    "all": "all four",
}
V: dict[str, str] = {}


def _round(x: float, d: int) -> Decimal:
    """Half-up decimal rounding (avoids binary ties such as -24.65 printing as -24.6); -0 becomes 0."""
    q = Decimal(repr(round(float(x), 9))).quantize(
        Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP
    )
    return q if q != 0 else Decimal(0).quantize(Decimal(1).scaleb(-d))


def pp(x: float, sign: bool = True) -> str:
    """Percentage points or percent with one decimal; LaTeX minus sign; zero printed unsigned."""
    q = _round(100 * x, 1)
    s = f"{q:+}" if (sign and q != 0) else f"{q}"
    return s.replace("-", "$-$")


def num(x: float, d: int = 2) -> str:
    return f"{_round(x, d)}".replace("-", "$-$")


def put(key: str, val: str) -> None:
    assert key not in V, key
    V[key] = val


def main() -> None:
    GEN.mkdir(parents=True, exist_ok=True)
    meta = json.loads((M4 / "run_meta.json").read_text())
    f = pd.read_parquet(M4 / "faults.parquet")
    cal = pd.read_csv(M4 / "calibration.csv")
    rules = {
        "pre": pd.read_csv(M4 / "recall_gains.csv"),
        "dir": pd.read_csv(M4 / "recall_gains_direction_aware.csv"),
    }

    # ---- run metadata
    for k in ("python", "numpy", "pandas", "scipy", "statsmodels"):
        put(f"meta.{k}", meta[k])
    put("meta.runtime", str(meta["runtime_s"]))
    put("meta.workers", str(meta["workers"]))
    put("meta.seeds", str(len(meta["seeds"])))
    put("meta.nlow", str(meta["series"]["low_main"]))
    put("meta.nhigh", str(meta["series"]["high_main"]))
    put("meta.nlowpilot", str(meta["series"]["low_pilot"]))
    put("meta.nhighpilot", str(meta["series"]["high_pilot"]))
    put("meta.mlow", f"{meta['magnitudes']['low_main']:g}")
    put("meta.mhigh", f"{meta['magnitudes']['high_main']:g}")
    put("meta.faultrows", f"{len(f):,}".replace(",", "{,}"))
    put("meta.calcells", str(len(cal)))
    put("meta.infeasible", str(int((~cal.feasible).sum())))
    put("meta.bottomgrid", str(int((cal.grid_index == 0).sum())))
    inf = cal[~cal.feasible]
    put("meta.infeasible.ratemin", num(inf.clean_rate_per_100.min()))
    put("meta.infeasible.ratemax", num(inf.clean_rate_per_100.max()))

    # ---- recall and gains, both rules
    for rule, g in rules.items():
        for _, r in g.iterrows():
            base = f"{rule}.{ARM[r.arm]}.{r.detector}.{r.config}.B{r.budget:g}"
            put(f"{base}.recall", pp(r.recall, sign=False))
            if r.config != "none":
                put(f"{base}.gain", pp(r.gain))
                put(f"{base}.lo", pp(r.gain_lo))
                put(f"{base}.hi", pp(r.gain_hi))
        for (arm, cfg, b), s in g.groupby(["arm", "config", "budget"]):
            if cfg != "none":
                put(f"range.{rule}.{ARM[arm]}.{cfg}.B{b:g}.min", pp(s.gain.min()))
                put(f"range.{rule}.{ARM[arm]}.{cfg}.B{b:g}.max", pp(s.gain.max()))
            put(
                f"range.{rule}.{ARM[arm]}.{cfg}.B{b:g}.recallmin",
                pp(s.recall.min(), sign=False),
            )
            put(
                f"range.{rule}.{ARM[arm]}.{cfg}.B{b:g}.recallmax",
                pp(s.recall.max(), sign=False),
            )
        # K1 and H1 counts at B = 3
        g3 = g[g.budget == 3.0]
        single = g3[g3.config.isin(["G1", "G2", "G3", "G4"])]
        k1 = single[(single.gain >= 0.05) & (single.gain_lo > 0)]
        put(f"k1.{rule}.n", str(len(k1)))
        for arm in ARM:
            put(f"k1.{rule}.{ARM[arm]}.n", str(int((k1.arm == arm).sum())))
        h1 = 0
        for (arm, d), s in g3.groupby(["arm", "detector"]):
            t, v = s[s.config == "time"].iloc[0], s[s.config == "value"].iloc[0]
            h1 += int(h1_rules(t.gain, v.gain)[1])
        put(f"h1.{rule}.n", str(h1))
        put(f"h1.{rule}.of", str(g3.groupby(["arm", "detector"]).ngroups))

    # ---- H3 (low-count downward faults, B = 3)
    low3 = f[(f.arm == "low_main") & (f.budget == 3.0) & f.kind.isin(DOWN)]
    h3rows = []
    for rule, col in (("pre", "detected"), ("dir", "detected_dir")):
        for cfg in ("none", "G2", "all"):
            w = (
                per_series(low3[low3.config == cfg], col=col)
                .reset_index()
                .pivot(index="series", columns="detector", values="detected")
            )
            for d in DETS:
                put(f"h3.{rule}.{cfg}.{d}.recall", pp(w[d].mean(), sign=False))
            diffs = []
            for d in SINGLE_DAY:
                m, lo, hi, _ = boot((w["cusum"] - w[d]).to_numpy())
                put(f"h3.{rule}.{cfg}.{d}.diff", pp(m))
                put(f"h3.{rule}.{cfg}.{d}.lo", pp(lo))
                put(f"h3.{rule}.{cfg}.{d}.hi", pp(hi))
                diffs.append(m)
                h3rows.append((rule, cfg, d, w[d].mean(), m, lo, hi))
            put(f"h3.{rule}.{cfg}.diffmin", pp(min(diffs)))
            put(f"h3.{rule}.{cfg}.diffmax", pp(max(diffs)))
            sd = [w[d].mean() for d in SINGLE_DAY]
            put(f"h3.{rule}.{cfg}.sdmin", pp(min(sd), sign=False))
            put(f"h3.{rule}.{cfg}.sdmax", pp(max(sd), sign=False))

    # ---- recall by kind (direction-aware, no gates, low-count): single-day detectors on downward kinds
    kd = (
        f[
            (f.arm == "low_main")
            & (f.budget == 3.0)
            & (f.config == "none")
            & f.detector.isin(SINGLE_DAY)
            & f.kind.isin(DOWN)
        ]
        .groupby(["detector", "kind"])
        .detected_dir.mean()
    )
    put("kind.dir.low.none.sd.down.min", pp(kd.min(), sign=False))
    put("kind.dir.low.none.sd.down.max", pp(kd.max(), sign=False))
    for d in ("rolling_z", "c_chart"):
        put(f"kind.dir.low.none.{d}.down.max", pp(kd[d].max(), sign=False))
    # upward shifts credited under drop-only with the pre-registered rule
    up = (
        f[
            (f.arm == "low_main")
            & (f.budget == 3.0)
            & (f.config == "G2")
            & (f.kind == "shift_up")
        ]
        .groupby("detector")
        .detected.mean()
    )
    put("artefact.low.G2.shiftup.min", pp(up.min(), sign=False))
    put("artefact.low.G2.shiftup.max", pp(up.max(), sign=False))

    # ---- calibrated thresholds and the score floor
    for _, r in cal.iterrows():
        put(f"k.{ARM[r.arm]}.{r.detector}.{r.config}.B{r.budget:g}", num(r.k))
    # score floor on low-count data: a zero day scores -lam/sqrt(max(lam, 0.25)) on the c-chart.
    # Share of scored, unmasked low-count days (calibration + test years, clean series) on which even a
    # zero could reach the no-gate threshold at B = 3.
    sys.path.insert(0, str(ROOT / "src"))
    from gates.detectors import expected
    from gates.series import WARMUP, build_arms

    arm = build_arms()["low_main"]
    dow = arm.dates.dayofweek.to_numpy()
    days = ~arm.mask & (np.arange(len(arm.dates)) >= WARMUP)
    zs = []
    for x in arm.values:
        lam = expected(x, dow)["lam"][days]
        zs.append(lam / np.sqrt(np.maximum(lam, 0.25)))
    zs = np.concatenate(zs)
    kc = float(
        cal.set_index(["arm", "detector", "config", "budget"]).k[
            ("low_main", "c_chart", "none", 3.0)
        ]
    )
    put("floor.share", pp(float((zs >= kc).mean()), sign=False))
    put("floor.p99", num(float(np.percentile(zs, 99))))
    put("floor.median", num(float(np.median(zs))))

    # ---- delays and out-of-sample false-alert rates
    dl = pd.read_csv(M4 / "median_delay.csv")
    for _, r in dl.iterrows():
        for cfg in ("none", "G4", "time", "all"):
            put(f"delay.{ARM[r.arm]}.{r.detector}.{cfg}", f"{r[cfg]:.0f}")
    for arm in ARM:
        s = dl[dl.arm == arm]
        for cfg in ("none", "all"):
            put(f"delay.{ARM[arm]}.{cfg}.min", f"{s[cfg].min():.0f}")
            put(f"delay.{ARM[arm]}.{cfg}.max", f"{s[cfg].max():.0f}")
    tfr = pd.read_csv(M4 / "test_false_rate.csv")
    for _, r in tfr.iterrows():
        for cfg in ("none", "G2", "G4", "time", "all"):
            put(f"tfr.{ARM[r.arm]}.{r.detector}.{cfg}.B{r.budget:g}", num(r[cfg]))
    t3 = tfr[tfr.budget == 3.0]
    put("tfr.low.G2.B3.max", num(t3[t3.arm == "low_main"].G2.max()))

    # ---- GA4
    ga = pd.read_csv(M4 / "ga4_case.csv")
    for _, r in ga.iterrows():
        b = f"ga4.{r.regime}.{r.detector}.{r.config}.B{r.budget:g}"
        put(f"{b}.rate", num(r.alerts_per_100, 1))
        put(f"{b}.lo", num(r.ci_lo, 1))
        put(f"{b}.hi", num(r.ci_hi, 1))
        put(f"{b}.down", num(r.share_down))
        put(f"{b}.hol", pp(r.share_in_holiday, sign=False))
    for reg in ("low_count", "high_volume"):
        s = ga[(ga.regime == reg) & (ga.budget == 3.0)]
        put(f"ga4.{reg}.n", str(int(s.segments.iloc[0])))
        for cfg in ("none", "G2", "all", "value"):
            c = s[s.config == cfg]
            put(f"ga4.{reg}.{cfg}.B3.ratemin", num(c.alerts_per_100.min(), 1))
            put(f"ga4.{reg}.{cfg}.B3.ratemax", num(c.alerts_per_100.max(), 1))
            put(f"ga4.{reg}.{cfg}.B3.holmin", pp(c.share_in_holiday.min(), sign=False))
            put(f"ga4.{reg}.{cfg}.B3.holmax", pp(c.share_in_holiday.max(), sign=False))
    # share of scored days in the holiday fortnight (same definition as scripts/m4_ga4_case.py)
    dates = pd.date_range("2020-11-01", "2021-01-31", freq="D")
    mask = np.zeros(len(dates), bool)
    mask[:28] = True
    mask[(dates.month == 12) & dates.day.isin([24, 25, 26])] = True
    hol = (dates >= "2020-12-21") & (dates <= "2021-01-03")
    put("ga4.holdays", pp((~mask & hol).sum() / (~mask).sum(), sign=False))
    put("ga4.scored", str(int((~mask).sum())))

    # ---- frontier check
    fr = pd.read_csv(M4 / "frontier.csv")
    put("frontier.points", f"{len(fr):,}".replace(",", "{,}"))

    # V2 post-hoc diagnostics, linked to the saved experiment outputs.
    sens = ROOT / "results" / "sensitivity"
    cap = cal.loc[cal.budget == 3, "clean_rate_per_100"]
    put("cap.min", num(cap.min(), 3))
    put("cap.max", num(cap.max(), 3))
    inj = pd.read_csv(sens / "injections.csv")
    count = lambda n: f"{int(n):,}".replace(",", "{,}")
    put("inj.total", count(len(inj)))
    low = inj[inj.arm == "low_main"]
    put("inj.low", count(len(low)))
    put("inj.same", count(low.same.sum()))
    put("inj.share", pp(low.same.mean(), False))
    put("inj.highsame", count(inj[inj.arm == "high_main"].same.sum()))
    changed = pd.read_csv(sens / "downward_recall.csv", index_col=0)
    put("changed.cusum", pp(changed.loc["cusum", "changed"], False))
    put("changed.best", pp(changed.loc[SINGLE_DAY, "changed"].max(), False))
    rec = pd.read_csv(sens / "recovery.csv", index_col=0)
    for d in ("cusum", "sarima"):
        put(f"recovery.{d}", pp(rec.loc[d, "mean"], False))
    dur = pd.read_csv(M4 / "fault_strata.csv")
    sub = dur.query(
        "arm=='low_main' and budget==3 and config=='none' and detector=='cusum'"
    )
    for kind, days in (("drop", 1), ("outage", 1), ("shift_down", 28)):
        rate = sub[(sub.kind == kind) & (sub.duration == days)].recall_dir.item()
        put(f"duration.{kind}", pp(rate, False))
    contrast = pd.read_csv(sens / "time_vs_value.csv")
    for label, rule in (("pre", "detected"), ("dir", "detected_dir")):
        comp = contrast[contrast.rule == rule]
        put(f"original.{label}", str(comp.original.sum()))
        put(f"better.{label}", str((comp.direct_pp > 0).sum()))
        assert int(V[f"h1.{label}.n"]) == comp.with_positive.sum()
    sar = contrast.query(
        "arm=='high_main' and detector=='sarima' and rule=='detected'"
    ).iloc[0]
    for col in ("direct_pp", "lo_pp", "hi_pp"):
        put(f"direct.{col}", num(sar[col]))
    subset = fr.query("arm=='high_main' and detector=='rolling_z'")
    for cfg, row in (
        (
            "none",
            subset[subset.config == "none"].nlargest(3, "clean_rate_per_100").iloc[-1],
        ),
        ("G4", subset[subset.config == "G4"].nlargest(1, "clean_rate_per_100").iloc[0]),
    ):
        put(f"frontier.{cfg}.rate", num(row.clean_rate_per_100))
        put(f"frontier.{cfg}.recall", num(100 * row.recall_dir))
    grid = pd.read_csv(sens / "grid_sensitivity.csv").set_index(
        ["arm", "detector", "config", "quantiles"]
    )
    stores = pd.read_csv(sens / "store_bootstrap.csv").set_index(["arm", "detector"])
    table = [
        r"\begin{tabular}{llrrrr}",
        r"\toprule",
        r"Arm & Detector & 60 & 600 & Signed, 600 & Store interval, 60 \\",
        r"\midrule",
    ]
    for arm, short in ARM.items():
        put(f"stores.{short}", str(int(stores.loc[arm].stores.iloc[0])))
        for d in ("poisson", "c_chart", "rolling_z"):
            a, b = [grid.loc[arm, d, "G4", n] for n in (60, 600)]
            r = stores.loc[arm, d]
            if d == "poisson":
                for cfg in ("none", "G4"):
                    for n in (60, 600):
                        put(
                            f"rate.{short}.{cfg}.{n}",
                            num(grid.loc[arm, d, cfg, n].clean_rate, 3),
                        )
                for col in ("gain_pp", "lo_pp", "hi_pp"):
                    put(f"fine.{short}.{col}", num(b[col]))
            vals = [
                short.capitalize(),
                DET_TEX[d],
                num(a.gain_pp),
                num(b.gain_pp),
                num(b.gain_dir_pp),
                f"[{num(r.lo_pp)}, {num(r.hi_pp)}]",
            ]
            table.append(" & ".join(vals) + r" \\")
        if short == "low":
            table.append(r"\midrule")
    table += [r"\bottomrule", r"\end{tabular}"]
    (GEN / "tab_sensitivity.tex").write_text("\n".join(table) + "\n", encoding="utf8")

    # ---- numbers.tex
    lines = [
        "% Generated by scripts/m5_paper_assets.py. Do not edit.",
        "\\makeatletter",
        "\\newcommand{\\V}[1]{\\ifcsname v@#1\\endcsname\\csname v@#1\\endcsname\\else\\textbf{[??#1]}\\fi}",
    ]
    lines += [
        f"\\expandafter\\def\\csname v@{k}\\endcsname{{{v}}}" for k, v in V.items()
    ]
    lines.append("\\makeatother")
    (GEN / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- main table: gains at B = 3, both rules
    T = [
        "% Generated by scripts/m5_paper_assets.py. Do not edit.",
        "\\begin{tabular}{l" + "r" * len(DETS) + "}",
        "\\toprule",
        "Configuration & " + " & ".join(DET_TEX[d] for d in DETS) + " \\\\",
    ]
    for arm, title in (("low_main", "Low-count arm"), ("high_main", "High-volume arm")):
        T += [
            "\\midrule",
            f"\\multicolumn{{{len(DETS) + 1}}}{{l}}{{\\textit{{{title} ({V['meta.nlow' if arm == 'low_main' else 'meta.nhigh']} series)}}}} \\\\",
        ]
        for cfg in ("none", "G1", "G2", "G3", "G4", "value", "time", "all"):
            cells = []
            for d in DETS:
                a = (
                    rules["pre"]
                    .set_index(["arm", "detector", "config", "budget"])
                    .loc[(arm, d, cfg, 3.0)]
                )
                b = (
                    rules["dir"]
                    .set_index(["arm", "detector", "config", "budget"])
                    .loc[(arm, d, cfg, 3.0)]
                )
                if cfg == "none":
                    cells.append(f"{pp(a.recall, False)} / {pp(b.recall, False)}")
                else:
                    sa = "$^{*}$" if a.p_holm < 0.05 else ""
                    sb = "$^{*}$" if b.p_holm < 0.05 else ""
                    cells.append(f"{pp(a.gain)}{sa} / {pp(b.gain)}{sb}")
            T.append(f"{CFG_TEX[cfg]} & " + " & ".join(cells) + " \\\\")
    T += ["\\bottomrule", "\\end{tabular}"]
    (GEN / "tab_gates.tex").write_text("\n".join(T) + "\n", encoding="utf-8")

    # ---- H3 table
    T = [
        "% Generated by scripts/m5_paper_assets.py. Do not edit.",
        "\\begin{tabular}{lrrrrrr}",
        "\\toprule",
        " & \\multicolumn{2}{c}{No gates} & \\multicolumn{2}{c}{Drop-only} & \\multicolumn{2}{c}{All four gates} \\\\",
        "\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}\\cmidrule(lr){6-7}",
        "Detector & Primary & Signed & Primary & Signed & Primary & Signed \\\\",
        "\\midrule",
    ]
    for d in DETS:
        T.append(
            f"{DET_TEX[d]} & "
            + " & ".join(
                V[f"h3.{rule}.{cfg}.{d}.recall"]
                for cfg in ("none", "G2", "all")
                for rule in ("pre", "dir")
            )
            + " \\\\"
        )
    T += ["\\bottomrule", "\\end{tabular}"]
    (GEN / "tab_h3.tex").write_text("\n".join(T) + "\n", encoding="utf-8")

    # ---- GA4 table (B = 3)
    gd = [d for d in DETS if d != "sarima"]
    T = [
        "% Generated by scripts/m5_paper_assets.py. Do not edit.",
        "\\begin{tabular}{l" + "r" * len(gd) + "}",
        "\\toprule",
        "Configuration & " + " & ".join(DET_TEX[d] for d in gd) + " \\\\",
    ]
    for reg, title in (
        ("low_count", "Low-count segments"),
        ("high_volume", "High-volume segments"),
    ):
        T += [
            "\\midrule",
            f"\\multicolumn{{{len(gd) + 1}}}{{l}}{{\\textit{{{title} ({V[f'ga4.{reg}.n']})}}}} \\\\",
        ]
        for cfg in ("none", "G2", "G4", "all"):
            T.append(
                f"{CFG_TEX[cfg]} & "
                + " & ".join(V[f"ga4.{reg}.{d}.{cfg}.B3.rate"] for d in gd)
                + " \\\\"
            )
    T += ["\\bottomrule", "\\end{tabular}"]
    (GEN / "tab_ga4.tex").write_text("\n".join(T) + "\n", encoding="utf-8")

    # ---- appendix tables: recall gain with 95% CI, per rule, arm and budget
    for rule, g in rules.items():
        for arm in ARM:
            for b in (3.0, 1.0):
                s = g[(g.arm == arm) & (g.budget == b)].set_index(
                    ["config", "detector"]
                )
                T = [
                    "% Generated by scripts/m5_paper_assets.py. Do not edit.",
                    "\\begin{tabular}{l" + "c" * len(DETS) + "}",
                    "\\toprule",
                    "Config. & " + " & ".join(DET_TEX[d] for d in DETS) + " \\\\",
                    "\\midrule",
                ]
                for cfg in (
                    "none",
                    "G1",
                    "G2",
                    "G3",
                    "G4",
                    "all",
                    "all-G1",
                    "all-G2",
                    "all-G3",
                    "all-G4",
                    "value",
                    "time",
                ):
                    if cfg == "none":
                        T.append(
                            "none & "
                            + " & ".join(
                                pp(s.loc[(cfg, d)].recall, False) for d in DETS
                            )
                            + " \\\\[2pt]"
                        )
                        continue
                    gains = [
                        f"{pp(s.loc[(cfg, d)].gain)}{'$^{*}$' if s.loc[(cfg, d)].p_holm < 0.05 else ''}"
                        for d in DETS
                    ]
                    cis = [
                        f"{{\\tiny [{pp(s.loc[(cfg, d)].gain_lo)}, {pp(s.loc[(cfg, d)].gain_hi)}]}}"
                        for d in DETS
                    ]
                    T.append(
                        f"{cfg} & " + " & ".join(gains) + " \\\\[-2pt]"
                    )  # estimate row
                    T.append(
                        " & " + " & ".join(cis) + " \\\\[2pt]"
                    )  # its 95% CI, directly below
                T += ["\\bottomrule", "\\end{tabular}"]
                if arm == "high_main" and b == 1:
                    T[3] = T[3].replace("CUSUM", r"CUSUM$^{\dagger}$")
                (GEN / f"tab_full_{rule}_{ARM[arm]}_B{b:g}.tex").write_text(
                    "\n".join(T) + "\n", encoding="utf-8"
                )
    print(f"wrote {len(V)} numbers and tables to {GEN}")


if __name__ == "__main__":
    main()
