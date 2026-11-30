"""Main estimate for Hornsea 1 after Hornsea 2: triple difference, its parts and its time profile.

    python scripts/10_main_estimate.py
      -> results/main_estimate.csv        main specification, DiD, control sets, placebo date, by year
         results/gap_by_year.csv          sector gap by year, Hornsea 1 and each control
         results/event_study_halfyear.csv half-year coefficients (DiD and triple difference)
         results/block_length.csv         main estimate with 1-13 week bootstrap blocks
         results/by_windspeed.csv         post-event gap by wind-speed band (3-20 m/s)
         results/monthly_gap.csv          monthly gap, Hornsea 1 and pooled controls (figure)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402
from wakeloss.estimators import boot, gap, halfyear_event_study, pool, row, weekly_tables, windows  # noqa: E402
from wakeloss.expected import prepare  # noqa: E402

H = C.HORNSEA


def main() -> None:
    p = pd.read_parquet(C.PANEL)
    farms = [H["farm"]] + C.CONTROLS
    T = weekly_tables(p, farms, H["pre"], H["upwind"])
    h1 = T[H["farm"]]
    idx = h1.index
    ct = pool(T, C.CONTROLS, idx)
    A, B = windows(idx, *H["pre"]), windows(idx, *H["post"])

    rows = [row("Main: triple difference, five controls", boot(h1, ct, A, B, n=2000)),
            row("Hornsea 1 alone (DiD)", boot(h1, None, A, B, n=2000))]
    for name, fs in C.CONTROL_SETS.items():
        if name != "all five":
            rows.append(row(f"Triple difference, {name} controls", boot(h1, pool(T, fs, idx), A, B)))
    pa, pb = windows(idx, "2020-01-01", "2021-01-01"), windows(idx, "2021-01-01", H["pre"][1])
    rows += [row("Placebo date: 2021 vs 2020, five controls", boot(h1, ct, pa, pb)),
             row("Placebo date: 2021 vs 2020, Hornsea 1 alone", boot(h1, None, pa, pb))]
    for y in range(2023, 2026):
        rows.append(row(f"Year {y}, five controls", boot(h1, ct, A, windows(idx, f"{y}-01-01", f"{y + 1}-01-01"))))
    res = pd.DataFrame(rows)
    res.to_csv(C.RESULTS / "main_estimate.csv", index=False)
    print(res.to_string(index=False))

    yr = {}
    for f in farms:
        st = T[f].index
        yr[f] = {y: round(100 * gap(T[f][st.year == y]), 1) for y in range(2020, 2027)}
    gy = pd.DataFrame(yr)
    gy.index.name = "year"
    gy.to_csv(C.RESULTS / "gap_by_year.csv")
    print("\nGap by year, pp:\n", gy.to_string())

    ev = pd.concat([halfyear_event_study(h1, c, H["pre"], "2020-01-01", "2026-07-01", ramp=H["ramp"]).assign(model=m)
                    for m, c in [("Hornsea 1 alone (DiD)", None), ("triple difference, five controls", ct)]])
    ev.to_csv(C.RESULTS / "event_study_halfyear.csv", index=False)
    print("\n", ev.pivot_table(index="half_year", columns="model", values="coef_pp").to_string())

    bl = pd.DataFrame([row(f"{w}-week blocks", boot(h1, ct, A, B, weeks=w), block_weeks=w) for w in [1, 2, 4, 8, 13]])
    bl.to_csv(C.RESULTS / "block_length.csv", index=False)
    print("\n", bl.to_string(index=False))

    hw = prepare(p, H["farm"], H["pre"], H["upwind"], ws=(3, 20))
    hw = hw[(hw.time >= H["post"][0]) & (hw.time < H["post"][1])]
    hw["band"] = pd.cut(hw.ws100, [3, 5, 7, 9, 11, 13, 15, 20])
    g = hw.groupby(["band", "grp"], observed=True)[["cf", "exp"]].sum().unstack()
    bw = pd.DataFrame({"ratio_up": g[("cf", "up")] / g[("exp", "up")],
                       "ratio_other": g[("cf", "other")] / g[("exp", "other")]})
    bw["gap_pp"] = 100 * (bw.ratio_up - bw.ratio_other)
    bw.round(3).to_csv(C.RESULTS / "by_windspeed.csv")
    print("\n", bw.round(3).to_string())

    def monthly(w):
        m = w.groupby(w.index.to_period("M")).sum()
        return 100 * (m[("cfw", "up")] / m[("expw", "up")] - m[("cfw", "other")] / m[("expw", "other")])
    mg = pd.DataFrame({"hornsea1_gap_pp": monthly(h1), "controls_gap_pp": monthly(ct)}).round(2)
    mg.index.name = "month"
    mg.to_csv(C.RESULTS / "monthly_gap.csv")


if __name__ == "__main__":
    np.random.seed(0)
    main()
