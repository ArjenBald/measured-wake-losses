"""Where the loss sits by wind direction, and how that compares with the layout geometry.

    python scripts/13_geometry.py [sectors|directional|exposure|calibration|continuous]
      -> results/sector_variants.csv         main triple difference with other exposure sectors / references
         results/directional_change.csv      post-minus-pre change of actual/expected by 10-degree bin
         results/exposure_by_direction.csv   geometric exposure of Hornsea 1 to Hornsea 2 (5-degree steps)
         results/exposure_vs_unit_loss.csv   exposure vs each unit's directional loss
         results/direction_calibration.csv   rotation of the internal-wake index that best fits pre-event unit
                                             shares (a check on the reanalysis wind direction)
         results/exposure_continuous.csv     slope of actual/expected on the exposure index (continuous
                                             treatment, no sector borders) and the implied energy
         results/exposure_residuals.csv      observed vs fitted change by 30-degree sector
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C, geometry as G, valuation as V  # noqa: E402
from wakeloss.estimators import block_boot, boot, weekly, windows  # noqa: E402
from wakeloss.expected import prepare  # noqa: E402
from wakeloss.units import SUB_ARRAY, UNITS, unit_expected, unit_panel  # noqa: E402

H = C.HORNSEA
FARMS = [H["farm"]] + C.CONTROLS
rng = np.random.default_rng(2026)

SECTOR_SETS = {
    "main: centre bearing 240-300": ([240, 270, 300], None),
    "layout: all exposed": ([0, 30, 60, 240, 270, 300, 330], None),
    "layout: west/north-west 270-330": ([270, 300, 330], None),
    "layout: north 0-60": ([0, 30, 60], None),
    "data: 210-300": ([210, 240, 270, 300], None),
    "vs unexposed: centre bearing 240-300": ([240, 270, 300], [90, 120, 150, 180]),
    "vs unexposed: west/NW 240-330": ([240, 270, 300, 330], [90, 120, 150, 180]),
    "vs unexposed: north 0-60": ([0, 30, 60], [90, 120, 150, 180]),
    "vs unexposed: all exposed": ([0, 30, 60, 240, 270, 300, 330], [90, 120, 150, 180]),
}


def sectors(p: pd.DataFrame) -> pd.DataFrame:
    """With a reference set, the comparison group is only those sectors instead of all others."""
    rows = []
    for label, (sec, ref) in SECTOR_SETS.items():
        T = {}
        for f in FARMS:
            h = prepare(p, f, H["pre"], sec)
            T[f] = weekly(h[h.sec.isin(sec + ref)] if ref else h)
        idx = T[H["farm"]].index
        ct = sum(T[f].reindex(idx, fill_value=0) for f in C.CONTROLS)
        A, B = windows(idx, *H["pre"]), windows(idx, *H["post"])
        pt, lo, hi = boot(T[H["farm"]], ct, A, B, n=500, rng=rng)
        pa, pb = windows(idx, "2020-01-01", "2021-01-01"), windows(idx, "2021-01-01", H["pre"][1])
        q, qlo, qhi = boot(T[H["farm"]], ct, pa, pb, n=500, rng=rng)
        rows.append({"variant": label, "sectors": " ".join(map(str, sec)),
                     "reference": "all other" if not ref else " ".join(map(str, ref)),
                     "estimate_pp": round(100 * pt, 1), "ci95_lo": round(100 * lo, 1), "ci95_hi": round(100 * hi, 1),
                     "placebo_pp": round(100 * q, 1), "placebo_lo": round(100 * qlo, 1), "placebo_hi": round(100 * qhi, 1)})
    r = pd.DataFrame(rows)
    r.to_csv(C.RESULTS / "sector_variants.csv", index=False)
    print(r.to_string(index=False))
    return r


def _change_by_bin(h: pd.DataFrame, act: str = "cf", exp: str = "exp") -> pd.Series:
    """Post-minus-pre change of actual/expected by 10-degree bin (pre window vs post to end of 2025)."""
    t = h.index if "time" not in h else h.time
    per = np.where((t >= H["pre"][0]) & (t < H["pre"][1]), "pre",
                   np.where((t >= H["post"][0]) & (t < C.VALUATION_YEARS[1]), "post", "x"))
    g = h.assign(per=per, b10=(h.wd100 % 360 // 10 * 10).astype(int))
    g = g[g.per != "x"].groupby(["b10", "per"])[[act, exp]].sum().unstack()
    return (g[(act, "post")] / g[(exp, "post")] - g[(act, "pre")] / g[(exp, "pre")]).reindex(range(0, 360, 10))


def directional(p: pd.DataFrame) -> pd.DataFrame:
    t = pd.DataFrame({f: _change_by_bin(prepare(p, f, H["pre"], H["upwind"])) for f in FARMS})
    t["controls_mean"] = t[C.CONTROLS].mean(axis=1)
    t["hornsea1_minus_controls"] = t[H["farm"]] - t.controls_mean
    t.index.name = "dir_from"
    (100 * t).round(2).to_csv(C.RESULTS / "directional_change.csv")
    print((100 * t[[H["farm"], "controls_mean", "hornsea1_minus_controls"]]).round(1).to_string())
    return t


def exposure(p: pd.DataFrame) -> pd.DataFrame:
    ex = G.exposure()
    ex.to_csv(C.RESULTS / "exposure_by_direction.csv", index=False)
    w = ex.pivot(index="dir_from", columns="sub_array", values="exposure")
    print("Exposure index (farm maximum = 1), every 30 degrees:\n", (w / w.farm.max()).loc[::6].round(2).to_string())
    d = unit_panel(p)
    ex10 = ex[ex.dir_from % 10 == 0]
    rows = []
    for s, u in SUB_ARRAY.items():
        x = unit_expected(d, u)
        x = x[x.ok & x.exp.notna() & (x.ws100 >= C.WS[0]) & (x.ws100 <= C.WS[1])]
        ch = _change_by_bin(x, "act", "exp")
        loss = G.smooth3((ch - ch.median()).values)
        raw = ex10[ex10.sub_array == s].set_index("dir_from").exposure.reindex(ch.index)
        e = G.smooth3(raw.values)
        rows.append({"sub_array": s, "unit": u, "corr_exposure_loss": round(np.corrcoef(e, loss)[0, 1], 2),
                     "peak_exposure_dir": int(raw.idxmax()), "deepest_loss_dir": int(ch.index[np.argmin(loss)])})
    r = pd.DataFrame(rows)
    r.to_csv(C.RESULTS / "exposure_vs_unit_loss.csv", index=False)
    print(r.to_string(index=False))
    f = w.farm / w.farm.max()
    print("30-degree sectors with farm exposure >= 0.3 of maximum:",
          sorted({int(((t + 15) // 30 % 12) * 30) for t in f[f >= 0.3].index}))
    return r


def calibration(p: pd.DataFrame) -> pd.DataFrame:
    """Before Hornsea 2: each unit's share of farm output by 10-degree bin against the internal-wake index of
    its sub-array; the best rotation of the index estimates the direction offset of the input winds."""
    ex = G.internal_exposure().pivot(index="dir_from", columns="sub_array", values="exposure")
    rel = -(ex.sub(ex.mean(axis=1), axis=0))                     # more shading than the others -> lower share
    d = unit_panel(p)
    d = d[(d.index >= "2020-01-01") & (d.index < H["pre"][1]) & (d.ws100 >= C.WS[0]) & (d.ws100 <= C.WS[1])]
    d = d[(d[UNITS] > 0.02).all(axis=1) | (d.ws100 < 6)]          # all three units running
    t = d.groupby((d.wd100 % 360 // 10 * 10).astype(int))[UNITS].sum()
    obs = t.div(t.sum(axis=1), axis=0)
    obs = obs / obs.mean()
    rows = []
    for sh in range(-60, 61, 10):
        r = {"rotation_deg": sh}
        for s, u in SUB_ARRAY.items():
            pred = np.roll(G.smooth3(rel[s].values), sh // 10)
            r[s] = round(np.corrcoef(pred, G.smooth3(obs[u].values))[0, 1], 3)
        r["mean"] = round(np.mean([r[s] for s in SUB_ARRAY]), 3)
        rows.append(r)
    res = pd.DataFrame(rows)
    res.to_csv(C.RESULTS / "direction_calibration.csv", index=False)
    print(res.to_string(index=False))
    print("best rotation:", int(res.loc[res["mean"].idxmax()].rotation_deg), "degrees")
    return res


def continuous(p: pd.DataFrame, wind: str = "ERA5", hours_per_row: int = 1, tag: str = "") -> pd.DataFrame:
    """The exposure index as a continuous treatment. For each clean 5-11 m/s hour, E = farm exposure at the
    hour's wind direction (optionally rotated by the -10 degree offset from the calibration). Slope of
    actual/expected on E (weighted by expected output), post minus pre, at Hornsea 1, minus the same at the
    pooled controls evaluated with Hornsea 1's exposure curve. Energy = -slope x expected energy x E summed over
    2023-2025 non-instructed 5-11 m/s hours. hours_per_row = 3 for the 3-hourly CERRA sample."""
    ex = G.exposure()
    E_of = G.interpolator(ex)
    p = p[p.time < C.VALUATION_YEARS[1]]
    hh = {f: prepare(p, f, H["pre"], H["upwind"]) for f in FARMS}
    hc = V.hourly_loss(p, H, (-1.0, -1.0, -1.0), sectors=list(range(0, 360, 30)))
    hc = hc[(hc.time >= C.VALUATION_YEARS[0]) & (hc.time < C.VALUATION_YEARS[1])]

    def suff(h, rot):
        E = E_of(h.wd100.values + rot)
        d = pd.DataFrame({"week": h.week.dt.start_time.values, "S0": h.exp.values, "S1": h.exp.values * E,
                          "S2": h.exp.values * E * E, "T0": h.cf.values, "T1": h.cf.values * E})
        return d.groupby("week").sum()

    def slope(t):
        s = t.sum()
        return (s.S0 * s.T1 - s.S1 * s.T0) / (s.S0 * s.S2 - s.S1 ** 2)

    rows, resid = [], []
    for rot in (0, -10):
        tabs = {f: suff(hh[f], rot) for f in FARMS}
        idx = tabs[H["farm"]].index
        tabs = {f: t.reindex(idx, fill_value=0) for f, t in tabs.items()}
        ct = sum(tabs[f] for f in C.CONTROLS)
        A, B = windows(idx, *H["pre"]), windows(idx, H["post"][0], C.VALUATION_YEARS[1])
        expE = hours_per_row * (hc.loss_pt.values * E_of(hc.wd100.values + rot)).sum() / 3 / 1e3
        for ctrl in (True, False):
            def stat(a, b, ctrl=ctrl):
                d1 = slope(tabs[H["farm"]].loc[b]) - slope(tabs[H["farm"]].loc[a])
                return d1 - (slope(ct.loc[b]) - slope(ct.loc[a])) if ctrl else d1
            pt, lo, hi = block_boot(stat, A, B, n=500, rng=rng)
            rows.append({"wind": wind, "rotation_deg": rot, "controls": "five" if ctrl else "none",
                         "slope_pp_per_unit_exposure": round(100 * pt, 2), "ci95_lo": round(100 * lo, 2),
                         "ci95_hi": round(100 * hi, 2), "loss_GWh_per_yr": round(-pt * expE, 1),
                         "loss_GWh_lo": round(-hi * expE, 1), "loss_GWh_hi": round(-lo * expE, 1)})
        beta = slope(tabs[H["farm"]].loc[B]) - slope(tabs[H["farm"]].loc[A]) - (slope(ct.loc[B]) - slope(ct.loc[A]))
        h1 = hh[H["farm"]]
        Ebar = np.average(E_of(h1.wd100.values + rot), weights=h1.exp.values)
        for sec in range(0, 360, 30):
            def change(h):
                x = h[(h.wd100 + rot + 15) // 30 % 12 * 30 == sec]
                a = x[(x.time >= H["pre"][0]) & (x.time < H["pre"][1])]
                b = x[(x.time >= H["post"][0]) & (x.time < C.VALUATION_YEARS[1])]
                return b.cf.sum() / b.exp.sum() - a.cf.sum() / a.exp.sum()
            obs = change(h1) - np.mean([change(hh[f]) for f in C.CONTROLS])
            Es = E_of(np.arange(sec - 15, sec + 15)).mean()
            resid.append({"wind": wind, "rotation_deg": rot, "sector": sec, "exposure": round(Es, 2),
                          "observed_change_pp": round(100 * obs, 1), "fitted_pp": round(100 * beta * (Es - Ebar), 1)})
    out, rs = pd.DataFrame(rows), pd.DataFrame(resid)
    out.to_csv(C.RESULTS / f"exposure_continuous{tag}.csv", index=False)
    rs.to_csv(C.RESULTS / f"exposure_residuals{tag}.csv", index=False)
    print(out.to_string(index=False))
    print(rs[rs.rotation_deg == 0].set_index("sector")[["exposure", "observed_change_pp", "fitted_pp"]].to_string())
    return out


STEPS = {"sectors": sectors, "directional": directional, "exposure": exposure, "calibration": calibration,
         "continuous": continuous}

if __name__ == "__main__":
    panel_ = pd.read_parquet(C.PANEL)
    for s in sys.argv[1:] or list(STEPS):
        print(f"\n== {s}")
        STEPS[s](panel_)
