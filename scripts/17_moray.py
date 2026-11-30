"""Moray East after Moray West: the Hornsea method transferred unchanged, and a dose-response check.

    python scripts/17_moray.py [tests|dose|placebo]
      -> results/moray_tests.csv         pre/post change of the sector gap (210-270 vs other) and placebos
         results/moray_monthly_gap.csv   monthly gap (figure)
         results/moray_dose.csv          dose-response slopes (src/wakeloss/moray.py)
         results/moray_dose_bins.csv     gap by dose bin
         results/moray_dose_placebos.csv the same slope where no Moray West wake is possible

Moray West lies at 239 degrees, about 20 km from Moray East: exposure sectors 210/240/270. Pre = Moray East at
full output, no Moray West (2021-08 to 2024-04); Moray West commissioning excluded (2024-05 to 2025-03);
post = 2025-04 to 2026-10. No control-farm adjustment: the only other farms in the Moray Firth are the
neighbours themselves, and the Hornsea controls are 400+ km away (Walney 1+2 serves as a placebo farm).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C, moray  # noqa: E402
from wakeloss.estimators import boot, weekly, windows  # noqa: E402
from wakeloss.expected import prepare  # noqa: E402

M = C.MORAY
rng = np.random.default_rng(2026)
END = M["post"][1]
BINS = [-0.01, 0.2, 0.4, 0.6, 0.8, 1.5]


def change(h: pd.DataFrame, a: tuple, b: tuple) -> tuple:
    w = weekly(h)
    return boot(w, None, windows(w.index, *a), windows(w.index, *b), rng=rng)


def tests(p: pd.DataFrame) -> pd.DataFrame:
    cases = [("Moray East: Moray West upwind 210-270 vs other", "moray_east", M["upwind"], M["pre"]),
             ("Placebo sector: Moray East, 30-90 vs other", "moray_east", [30, 60, 90], M["pre"]),
             ("Placebo farm: Walney 1+2, 210-270 vs other", "walney12", M["upwind"], M["pre"]),
             ("Placebo farm: Hornsea 1, 210-270 vs other (Hornsea 2 already there)", "hornsea1", M["upwind"],
              ("2022-09-01", M["pre"][1]))]
    rows = []
    for label, farm, up, pre in cases:
        h = prepare(p, farm, pre, up)
        pt, lo, hi = change(h, pre, M["post"])
        rows.append({"test": label, "change_pp": round(100 * pt, 1), "ci95_lo": round(100 * lo, 1),
                     "ci95_hi": round(100 * hi, 1), "hours_post": int((h.time >= M["post"][0]).sum())})
    me = prepare(p, "moray_east", M["pre"], M["upwind"])
    pt, lo, hi = change(me, (M["pre"][0], "2023-01-01"), ("2023-01-01", M["pre"][1]))
    rows.append({"test": "Placebo date: 2023-24 vs 2021-22 (both pre)", "change_pp": round(100 * pt, 1),
                 "ci95_lo": round(100 * lo, 1), "ci95_hi": round(100 * hi, 1)})
    res = pd.DataFrame(rows)
    res.to_csv(C.RESULTS / "moray_tests.csv", index=False)
    print(res.to_string(index=False))
    g = me[me.time >= M["pre"][0]].groupby(["month", "grp"])[["cf", "exp"]].sum().unstack()
    m = pd.DataFrame({"R_up": g[("cf", "up")] / g[("exp", "up")], "R_other": g[("cf", "other")] / g[("exp", "other")]})
    m["gap"] = m.R_up - m.R_other
    m.index = m.index.to_timestamp()
    m.index.name = "month"
    m.round(4).to_csv(C.RESULTS / "moray_monthly_gap.csv")
    return res


def _dose_sample(p, farm="moray_east", up=M["upwind"]) -> tuple:
    me = prepare(p, farm, M["pre"], up)
    dose = moray.mw_dose(p)
    d = me[(me.time >= moray.MW_START) & (me.time < END)].merge(dose, on="time", how="inner").reset_index(drop=True)
    return me, d


def dose(p: pd.DataFrame) -> pd.DataFrame:
    me, d = _dose_sample(p)
    rows = [{"version": "Moray West period, dose = output / potential", **moray.dose_boot(d, "dose", rng=rng)},
            {"version": "Moray West period, dose = declared availability (MEL)", **moray.dose_boot(d, "dose_mel", rng=rng)},
            {"version": "Moray West not instructed", **moray.dose_boot(d[d.mw_instr == 0], "dose", rng=rng)},
            {"version": "Moray West instructed (curtailment dose)", **moray.dose_boot(d[d.mw_instr > 0], "dose", rng=rng)}]
    pre = me[(me.time >= M["pre"][0]) & (me.time < M["pre"][1])].assign(dose=0.0, dose_mel=0.0, mw_instr=0)
    dd = pd.concat([pre, d], ignore_index=True)
    rows.append({"version": "pre (dose 0) + Moray West period", **moray.dose_boot(dd, "dose", rng=rng)})
    res = pd.DataFrame(rows)
    res.to_csv(C.RESULTS / "moray_dose.csv", index=False)
    print(res.to_string(index=False))
    d["bin"] = pd.cut(d.dose, BINS, labels=["0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8+"])
    g = d.groupby(["bin", "grp"], observed=True)[["cf", "exp"]].sum()
    b = (g.cf / g.exp).unstack()
    b["gap_pp"] = 100 * (b["up"] - b["other"])
    b["hours_up"] = d[d.grp == "up"].groupby("bin", observed=True).size()
    b["dose_mean_up"] = d[d.grp == "up"].groupby("bin", observed=True).dose.mean()
    r = pre.groupby("grp")[["cf", "exp"]].sum()
    b.loc["pre (no Moray West)"] = [np.nan, np.nan, 100 * ((r.cf / r.exp)["up"] - (r.cf / r.exp)["other"]),
                                    (pre.grp == "up").sum(), 0.0]
    b.round(3).to_csv(C.RESULTS / "moray_dose_bins.csv")
    print(b.round(3).to_string())
    return res


def placebo(p: pd.DataFrame) -> pd.DataFrame:
    """Moray East 30-90 vs the unwaked sectors (210-270 left out), and Walney 1+2 210-270, against the same
    hourly Moray West dose."""
    rows = []
    for lab, farm, up in [("placebo sector: Moray East 30-90 vs unwaked", "moray_east", [30, 60, 90]),
                          ("placebo farm: Walney 1+2 210-270", "walney12", M["upwind"])]:
        _, d = _dose_sample(p, farm, up)
        if farm == "moray_east":
            d = d[~d.sec.isin(M["upwind"])]
        for x in ["dose", "dose_mel"]:
            rows.append({"version": f"{lab}, {x}", **moray.dose_boot(d, x, rng=rng)})
    r = pd.DataFrame(rows)
    r.to_csv(C.RESULTS / "moray_dose_placebos.csv", index=False)
    print(r.to_string(index=False))
    return r


STEPS = {"tests": tests, "dose": dose, "placebo": placebo}

if __name__ == "__main__":
    panel_ = pd.read_parquet(C.PANEL)
    for s in sys.argv[1:] or list(STEPS):
        rng.bit_generator.state = np.random.default_rng(2026).bit_generator.state  # each step: same seed
        print(f"\n== {s}")
        STEPS[s](panel_)
