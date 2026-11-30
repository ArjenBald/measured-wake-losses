"""ERA5 against CERRA winds: is anything in the result an artefact of the reanalysis?

    python scripts/15_cerra.py [compare|main|units|moray|events|exposure]
      -> results/cerra_vs_era5.csv          direction and speed differences by farm and year
         results/cerra_gap_by_year.csv      sector gap by year with four wind inputs on the same hours
         results/cerra_shift_2021.csv       the 2021-vs-2020 jump at Hornsea 1 and the controls
         results/cerra_main.csv             main estimate with four wind inputs (DiD and three control sets)
         results/cerra_curve_validation.csv pre-curve fitted on one pre year, tested on the other
         results/cerra_units.csv            per-unit change, ERA5 vs CERRA
         results/cerra_moray.csv            Moray East pre/post and MEL-dose slope, ERA5 vs CERRA
         results/cerra_event_study.csv      half-year event study by control set, ERA5 vs CERRA
         results/cerra_exposure_continuous.csv  continuous-exposure slope with CERRA winds

The plan for the main re-estimate was fixed before its results were seen (docs/cerra_plan.md). Every
comparison is made on the same 3-hourly CERRA analysis hours for all wind inputs: ERA5 speed and direction,
CERRA speed and direction, and the two mixes that isolate direction and speed. The post window ends at the
end of 2025, as in the main estimate; Moray uses CERRA to its last full month.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import cerra, config as C, geometry as G, moray  # noqa: E402
from wakeloss.estimators import block_boot, boot, gap, halfyear_event_study, pool, row, weekly, weekly_tables, windows  # noqa: E402
from wakeloss.expected import prepare  # noqa: E402
from wakeloss.units import UNITS, unit_expected, unit_panel  # noqa: E402

H, M = C.HORNSEA, C.MORAY
FARMS = [H["farm"]] + C.CONTROLS
END = C.VALUATION_YEARS[1]
rng = np.random.default_rng(2026)


def _load(p):
    c = cerra.load()
    print(f"CERRA {c.time.min()} .. {c.time.max()}, {len(c)} farm-hours")
    return c


def compare(p: pd.DataFrame) -> None:
    c = _load(p)
    m = p.merge(c, on=["farm", "time"], how="inner")
    m = m[m.farm.isin(FARMS)].assign(year=lambda d: d.time.dt.year)
    m["ddir"] = cerra.circ_diff(m.wd100, m.wd_c)
    diag = m.groupby(["farm", "year"]).apply(lambda d: pd.Series({
        "hours": len(d), "dir_diff_mean_deg": d.ddir.mean(),
        "dir_diff_westerly_deg": d.loc[d.wd_c.between(225, 315), "ddir"].mean(),
        "dir_abs_diff_median_deg": d.ddir.abs().median(), "speed_ratio_era5_cerra": d.ws100.mean() / d.ws_c.mean(),
        "speed_corr": np.corrcoef(d.ws100, d.ws_c)[0, 1],
        "share_westerly_era5": d.wd100.between(225, 315).mean(),
        "share_westerly_cerra": d.wd_c.between(225, 315).mean()}), include_groups=False).round(3)
    diag.to_csv(C.RESULTS / "cerra_vs_era5.csv")
    gy, tests = [], []
    for wind in cerra.WINDS:
        q = cerra.on_cerra_hours(p, c, wind)
        T = weekly_tables(q, FARMS, H["pre"], H["upwind"])
        for f in FARMS:
            gy.append({"wind": wind, "farm": f, **{str(y): round(100 * gap(T[f][T[f].index.year == y]), 1)
                                                   for y in sorted(set(T[f].index.year)) if y >= 2020}})
        idx = T[H["farm"]].index
        A, B = windows(idx, "2020-01-01", "2021-01-01"), windows(idx, "2021-01-01", H["pre"][1])
        for cname in ["Irish Sea", "all five"]:
            ct = pool(T, C.CONTROL_SETS[cname], idx)
            h1 = T[H["farm"]]
            parts = {"hornsea1": (h1, None), "controls": (ct, None), "triple": (h1, ct)}
            r = {"wind": wind, "controls": cname}
            for k, (a, b) in parts.items():
                pt, lo, hi = boot(a, b, A, B, rng=rng)
                r.update({f"{k}_pp": round(100 * pt, 1), f"{k}_lo": round(100 * lo, 1), f"{k}_hi": round(100 * hi, 1)})
            tests.append(r)
    pd.DataFrame(gy).to_csv(C.RESULTS / "cerra_gap_by_year.csv", index=False)
    t = pd.DataFrame(tests)
    t.to_csv(C.RESULTS / "cerra_shift_2021.csv", index=False)
    print(diag.groupby("farm")[["dir_diff_westerly_deg", "speed_ratio_era5_cerra"]].mean().round(2).to_string())
    print(pd.DataFrame(gy).query("farm == 'hornsea1'").to_string(index=False))
    print(t.to_string(index=False))


def main_estimate(p: pd.DataFrame) -> None:
    c = _load(p)
    p = p[p.time < END]
    rows, cv = [], []
    for wind in cerra.WINDS:
        q = cerra.on_cerra_hours(p, c, wind)
        T = weekly_tables(q, FARMS, H["pre"], H["upwind"])
        h1 = T[H["farm"]]
        idx = h1.index
        A, B = windows(idx, *H["pre"]), windows(idx, H["post"][0], END)
        rows.append(row("none (DiD)", boot(h1, None, A, B, rng=rng), wind=wind, weeks_pre=len(A), weeks_post=len(B)))
        rows += [row(n, boot(h1, pool(T, fs, idx), A, B, rng=rng), wind=wind, weeks_pre=len(A), weeks_post=len(B))
                 for n, fs in C.CONTROL_SETS.items()]
        if wind not in ("ERA5", "CERRA"):
            continue
        for fit, test in [(("2020-01-01", "2021-01-01"), ("2021-01-01", H["pre"][1])),
                          (("2021-01-01", H["pre"][1]), ("2020-01-01", "2021-01-01"))]:
            for f in FARMS:
                h = prepare(q, f, fit, H["upwind"])
                t = h[(h.time >= test[0]) & (h.time < test[1])]
                cv.append({"wind": wind, "farm": f, "fit": fit[0][:4], "test": test[0][:4], "hours": len(t),
                           "bias_cf": round((t.cf - t.exp).mean(), 4), "mae_cf": round((t.cf - t.exp).abs().mean(), 4)})
    res = pd.DataFrame(rows).rename(columns={"specification": "controls"})
    res.insert(0, "wind", res.pop("wind"))
    res.to_csv(C.RESULTS / "cerra_main.csv", index=False)
    cv = pd.DataFrame(cv)
    cv.to_csv(C.RESULTS / "cerra_curve_validation.csv", index=False)
    print(res.to_string(index=False))
    print(cv.groupby(["wind", "fit"])[["bias_cf", "mae_cf"]].mean().round(4).to_string())


def units(p: pd.DataFrame) -> None:
    c = _load(p)
    c = c[c.farm == H["farm"]].set_index("time")[["ws_c", "wd_c"]]
    d0 = unit_panel(p).join(c, how="inner")
    names = dict(zip(UNITS, ["west (T_HOWAO-1)", "centre (T_HOWAO-2)", "east (T_HOWAO-3)"]))
    rows = []
    for wind in ["ERA5", "CERRA"]:
        ws, wd = cerra.WINDS[wind]
        d = d0.assign(ws100=d0[ws], wd100=d0[wd])
        d["sec"] = ((d.wd100 + 15) // 30 % 12 * 30).astype(int)
        d["wsb"] = (d.ws100 * 2).round() / 2
        d["grp"] = np.where(d.sec.isin(H["upwind"]), "up", "other")
        W = {}
        for u in UNITS:
            x = unit_expected(d, u)
            x = x[x.ok & x.exp.notna() & (x.ws100 >= C.WS[0]) & (x.ws100 <= C.WS[1])]
            w = x.assign(cf=x.act, exp=x.exp, capacity_mw=1.0, week=x.index.to_period("W"))
            W[u] = weekly(w)
        idx = W[UNITS[0]].index
        W = {u: t.reindex(idx, fill_value=0) for u, t in W.items()}
        A, B = windows(idx, *H["pre"]), windows(idx, H["post"][0], END)
        for k in UNITS + ["west - east"]:
            if k in W:
                est = boot(W[k], None, A, B, rng=rng)
            else:
                def stat(a, b):
                    return (gap(W[UNITS[0]].loc[b]) - gap(W[UNITS[0]].loc[a])) - (gap(W[UNITS[2]].loc[b]) - gap(W[UNITS[2]].loc[a]))
                est = block_boot(stat, A, B, rng=rng)
            rows.append(row(names.get(k, "west minus east"), est, wind=wind, hours=len(d)))
    r = pd.DataFrame(rows).rename(columns={"specification": "unit", "estimate_pp": "change_pp"})
    r.to_csv(C.RESULTS / "cerra_units.csv", index=False)
    print(r.pivot_table(index="unit", columns="wind", values=["change_pp", "ci95_lo", "ci95_hi"]).to_string())


def moray_check(p: pd.DataFrame) -> None:
    c = _load(p)
    end = (c.time.max().to_period("M") + 1).start_time
    p = p[p.time < end]
    dose = moray.mw_dose(p)
    rows = []
    for wind in ["ERA5", "CERRA"]:
        q = cerra.on_cerra_hours(p, c, wind)
        for f in ["moray_east", "walney12"]:
            h = prepare(q, f, M["pre"], M["upwind"])
            w = weekly(h)
            est = boot(w, None, windows(w.index, *M["pre"]), windows(w.index, M["post"][0], end), rng=rng)
            rows.append(row(f"pre/post, post {M['post'][0][:7]} to {(end - pd.Timedelta(days=1)):%Y-%m}", est,
                            wind=wind, farm=f, hours=len(h)))
            dd = h[h.time >= moray.MW_START].merge(dose, on="time", how="inner")
            b = moray.dose_boot(dd, "dose_mel", rng=rng)
            rows.append({"specification": "MEL-dose slope, pp per full Moray West", "estimate_pp": b["effect_pp_per_full_MW"],
                         "ci95_lo": b["ci95_lo"], "ci95_hi": b["ci95_hi"], "wind": wind, "farm": f, "hours": b["hours"]})
    r = pd.DataFrame(rows)
    r.to_csv(C.RESULTS / "cerra_moray.csv", index=False)
    print(r.to_string(index=False))


def events(p: pd.DataFrame) -> None:
    c = _load(p)
    p = p[p.time < END]
    out = []
    for wind in ["ERA5", "CERRA"]:
        q = cerra.on_cerra_hours(p, c, wind)
        T = weekly_tables(q, FARMS, H["pre"], H["upwind"])
        h1 = T[H["farm"]]
        for cname, fs in [*C.CONTROL_SETS.items(), ("none (Hornsea 1 alone)", None)]:
            ct = pool(T, fs, h1.index) if fs else None
            ev = halfyear_event_study(h1, ct, H["pre"], "2020-01-01", "2025-07-01", ramp=H["ramp"])
            out.append(ev.assign(wind=wind, controls=cname))
    r = pd.concat(out)
    r.to_csv(C.RESULTS / "cerra_event_study.csv", index=False)
    print(r.pivot_table(index=["controls", "half_year"], columns="wind", values="coef_pp").to_string())
    pre = r[r.pre_event]
    print("pre-event half-years whose CI excludes 0:\n", pre[(pre.ci95_lo > 0) | (pre.ci95_hi < 0)].to_string(index=False))


def exposure(p: pd.DataFrame) -> None:
    c = _load(p)
    out, rs = [], []
    for wind in ["ERA5", "CERRA"]:
        o, r = G.exposure_slope(cerra.on_cerra_hours(p, c, wind), hours_per_row=3, rng=rng)
        out.append(o.assign(wind=wind))
        rs.append(r.assign(wind=wind))
    o = pd.concat(out)
    o.to_csv(C.RESULTS / "cerra_exposure_continuous.csv", index=False)
    pd.concat(rs).to_csv(C.RESULTS / "cerra_exposure_residuals.csv", index=False)
    print(o.to_string(index=False))


if __name__ == "__main__":
    panel_ = pd.read_parquet(C.PANEL)
    steps = {"compare": compare, "main": main_estimate, "units": units, "moray": moray_check, "events": events, "exposure": exposure}
    for s in sys.argv[1:] or list(steps):
        rng.bit_generator.state = np.random.default_rng(2026).bit_generator.state  # each step: same seed
        print(f"\n== {s}")
        steps[s](panel_)
