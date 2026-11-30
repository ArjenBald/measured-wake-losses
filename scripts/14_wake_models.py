"""Engineering wake models as a benchmark for the measured loss (src/wakeloss/wakemodel.py).

    python scripts/14_wake_models.py [models|ti|like|offset]
      -> results/wakemodel_summary.csv       energy with internal wakes, with Hornsea 2, loss by sub-array
         results/wakemodel_directional.csv   with/without Hornsea 2 ratio by 5-degree direction, 5-11 m/s
         results/wakemodel_sectors.csv       modelled change of the sector gap for the sector sets
         results/wakemodel_ti.csv            loss for turbulence intensity 4-10 %
         results/wakemodel_like_for_like.csv model loss at 5-11 m/s put on the empirical expected output
         results/direction_offset.csv        best rotation of the TurbOPark directional loss against the
                                             measured one, by stability and veer class
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C, geometry as G, valuation as V, wakemodel as M  # noqa: E402
from wakeloss.expected import prepare  # noqa: E402

H = C.HORNSEA
SECTORS = {"240-300": [240, 270, 300], "270-330": [270, 300, 330], "0-60": [0, 30, 60],
           "210-300": [210, 240, 270, 300]}


def run_models() -> None:
    clim = M.climate()
    wt1, wfms = M.models()
    summ, dirs, secs = [], [], []
    for name in ["turbopark", "bastankhah"]:
        both, alone, h1 = M.simulate(wfms[name])
        free = np.broadcast_to(wt1.power(M.WS)[None, None, :], alone.shape)
        for part, idx in [("farm", slice(None))] + [(s, (h1.sub_array == s).values) for s in M.PARTS]:
            g, a, b = M.aep(free, clim, idx), M.aep(alone, clim, idx), M.aep(both, clim, idx)
            summ.append({"model": name, "part": part, "gross_GWh": round(g, 1), "with_internal_wakes_GWh": round(a, 1),
                         "with_H2_GWh": round(b, 1), "internal_wake_loss_pct": round(100 * (1 - a / g), 2),
                         "loss_from_H2_GWh": round(a - b, 1), "loss_from_H2_pct": round(100 * (a - b) / a, 2),
                         "increase_of_wake_loss_pct": round(100 * ((g - b) / (g - a) - 1), 1)})
        dirs.append(M.directional(both, alone, clim, h1).assign(model=name))
        secs += [{"model": name, "sectors": k, "modelled_gap_change_pp": round(100 * M.sector_gap(both, alone, clim, up), 1)}
                 for k, up in SECTORS.items()]
    for nm, rows in [("summary", pd.DataFrame(summ)), ("directional", pd.concat(dirs)), ("sectors", pd.DataFrame(secs))]:
        rows.to_csv(C.RESULTS / f"wakemodel_{nm}.csv", index=False)
    print(pd.DataFrame(summ).to_string(index=False))
    print(pd.DataFrame(secs).to_string(index=False))


def ti_sensitivity() -> None:
    clim = M.climate()
    rows = []
    for ti in [0.04, 0.06, 0.08, 0.10]:
        wt1, wfms = M.models(ti)
        for name, wfm in wfms.items():
            t0 = time.time()
            both, alone, h1 = M.simulate(wfm)
            free = np.broadcast_to(wt1.power(M.WS)[None, None, :], alone.shape)
            a, b = M.aep(alone, clim), M.aep(both, clim)
            r = {"model": name, "TI": ti, "gross_GWh": round(M.aep(free, clim), 0), "alone_GWh": round(a, 0),
                 "loss_from_H2_GWh": round(a - b, 1), "loss_pct": round(100 * (a - b) / a, 2)}
            for s in M.PARTS:
                idx = (h1.sub_array == s).values
                ai, bi = M.aep(alone, clim, idx), M.aep(both, clim, idx)
                r[f"{s}_pct"] = round(100 * (ai - bi) / ai, 2)
            for k in ["240-300", "270-330"]:
                r[f"gap_{k}_pp"] = round(100 * M.sector_gap(both, alone, clim, SECTORS[k]), 1)
            rows.append(r)
            print(f"{name:28s} TI {ti:.2f}: loss {float(r['loss_from_H2_GWh']):6.1f} GWh ({float(r['loss_pct']):.2f} %), {time.time() - t0:.0f} s", flush=True)
    pd.DataFrame(rows).to_csv(C.RESULTS / "wakemodel_ti.csv", index=False)


def like_for_like() -> None:
    """Model loss restricted to what the data measure (5-11 m/s), as a share of the model's Hornsea 1 AEP, times
    the empirical expected output (availability-scaled, non-instructed hours, 2023-2025)."""
    p = pd.read_parquet(C.PANEL)
    emp = V.expected_energy(p, H["farm"], H["pre"], *C.VALUATION_YEARS).exp_mwh.sum() / 3 / 1e3
    clim = M.climate()
    _, wfms = M.models()
    rows = []
    for name in ["bastankhah", "turbopark"]:
        both, alone, _ = M.simulate(wfms[name])
        A = M.aep(alone, clim)
        for lab, sel in [("all speeds", slice(None)), ("5-11 m/s", (M.WS >= C.WS[0]) & (M.WS <= C.WS[1]))]:
            loss = M.aep(alone, clim, ws_sel=sel) - M.aep(both, clim, ws_sel=sel)
            rows.append({"model": name, "speeds": lab, "model_AEP_alone_GWh": round(A, 0), "model_loss_GWh": round(loss, 1),
                         "loss_pct_of_model_AEP": round(100 * loss / A, 2),
                         "on_empirical_baseline_GWh": round(loss / A * emp, 1), "empirical_expected_GWh": round(emp, 0),
                         "baseline_ratio_empirical_to_model": round(emp / A, 3)})
    r = pd.DataFrame(rows)
    r.to_csv(C.RESULTS / "wakemodel_like_for_like.csv", index=False)
    print(r.to_string(index=False))


def direction_offset() -> None:
    """Does the offset between modelled and measured directional loss depend on the atmosphere? For subsets by
    stability (air-sea temperature difference) and veer (ERA5 direction at 100 m minus 10 m), the measured
    post-minus-pre change of actual/expected by 10 degrees (relative to its median, 3-bin smoothed) is matched
    against TurbOPark's directional loss; the best rotation is reported (run `models` first)."""
    p = pd.read_parquet(C.PANEL)
    d = M.era5_point().set_index("valid_time")
    wd100 = np.degrees(np.arctan2(-d.u100, -d.v100)) % 360
    wd10 = np.degrees(np.arctan2(-d.u10, -d.v10)) % 360
    veer = ((wd100 - wd10 + 180) % 360 - 180).rename("veer")
    h = prepare(p, H["farm"], H["pre"], H["upwind"]).merge(veer, left_on="time", right_index=True, how="left")
    h["stab"] = pd.cut(h.dT_air_sea, [-99, -1, 0.5, 99], labels=["unstable", "neutral", "stable"]).astype(str)
    h["veer_class"] = pd.qcut(h.veer, 3, labels=["low veer", "mid veer", "high veer"]).astype(str)
    m = pd.read_csv(C.RESULTS / "wakemodel_directional.csv")
    m = m[(m.model == "turbopark") & (m.part == "farm") & (m.dir_from % 10 == 0)].set_index("dir_from")
    mv = G.smooth3(m.ratio_unweighted.sort_index().values - 1)

    def curve(g):
        per = np.where((g.time >= H["pre"][0]) & (g.time < H["pre"][1]), "pre",
                       np.where((g.time >= H["post"][0]) & (g.time < C.VALUATION_YEARS[1]), "post", "x"))
        t = g.assign(per=per, b10=(g.wd100 % 360 // 10 * 10).astype(int))
        t = t[t.per != "x"].groupby(["b10", "per"])[["cf", "exp"]].sum().unstack()
        ch = (t[("cf", "post")] / t[("exp", "post")] - t[("cf", "pre")] / t[("exp", "pre")]).reindex(range(0, 360, 10))
        return pd.Series(G.smooth3((ch - ch.median()).values), index=ch.index)

    subsets = {"all": h, **dict(tuple(h.groupby("stab"))), **dict(tuple(h.groupby("veer_class")))}
    rows = []
    for name, g in subsets.items():
        c = curve(g)
        ok = c.notna().values
        cor = {sh: np.corrcoef(np.roll(mv, sh // 10)[ok], c.values[ok])[0, 1] for sh in range(-90, 91, 10)}
        best = max(cor, key=cor.get)
        rows.append({"subset": name, "hours": len(g), "median_veer_deg": round(g.veer.median(), 1),
                     "corr_unrotated": round(cor[0], 2), "best_rotation_deg": best, "corr_best": round(cor[best], 2),
                     "deepest_loss_dir": int(c.idxmin())})
    r = pd.DataFrame(rows)
    r.to_csv(C.RESULTS / "direction_offset.csv", index=False)
    print(r.to_string(index=False))


STEPS = {"models": run_models, "ti": ti_sensitivity, "like": like_for_like, "offset": direction_offset}

if __name__ == "__main__":
    for s in sys.argv[1:] or list(STEPS):
        print(f"\n== {s}")
        STEPS[s]()
