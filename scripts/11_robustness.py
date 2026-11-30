"""Robustness of the Hornsea 1 estimate: controls, availability, the expected-output model, the clean-hour
filters, a synthetic control and the choice of hours.

    python scripts/11_robustness.py
      -> results/robustness_controls.csv      leave-one-out, single controls, clusters (+ placebo 2021 vs 2020)
         results/robustness_availability.csv  no adjustment / quarterly high-wind proxy / declared MEL
         results/curve_validation.csv         expected-output model fitted on one pre year, tested on the other
         results/filters.csv                  hours kept by each clean-hour filter
         results/filters_wind_climate.csv     wind-direction and speed distribution, all vs clean hours
         results/synthetic_control.csv        synthetic control and placebo-in-space
         results/hour_subsamples.csv          the estimate on each third of the hours (0,3,6.. / 1,4,7.. / 2,5,8..)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402
from wakeloss.estimators import boot, pool, row, weekly_tables, windows  # noqa: E402
from wakeloss.expected import prepare  # noqa: E402

H = C.HORNSEA
FARMS = [H["farm"]] + C.CONTROLS


def _windows(idx):
    return (windows(idx, *H["pre"]), windows(idx, *H["post"]),
            windows(idx, "2020-01-01", "2021-01-01"), windows(idx, "2021-01-01", H["pre"][1]))


def controls(T: dict) -> pd.DataFrame:
    h1 = T[H["farm"]]
    idx = h1.index
    A, B, pa, pb = _windows(idx)
    sets = {"all five": C.CONTROLS}
    sets.update({f"without {f}": [c for c in C.CONTROLS if c != f] for f in C.CONTROLS})
    sets.update({f"only {k}": v for k, v in C.CONTROL_SETS.items() if k != "all five"})
    sets.update({f"only {f}": [f] for f in C.CONTROLS})
    rows = []
    for name, fs in sets.items():
        ct = pool(T, fs, idx)
        e, pl = boot(h1, ct, A, B, n=500), boot(h1, ct, pa, pb, n=500)
        rows.append({**row(name, e), "placebo_pp": round(100 * pl[0], 1), "placebo_lo": round(100 * pl[1], 1),
                     "placebo_hi": round(100 * pl[2], 1)})
    return pd.DataFrame(rows)


def availability(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, arg in [("none", None), ("high-wind proxy", "proxy"), ("declared MEL (main)", "mel")]:
        T = weekly_tables(p, FARMS, H["pre"], H["upwind"], availability=arg)
        h1 = T[H["farm"]]
        idx = h1.index
        ct = pool(T, C.CONTROLS, idx)
        A, B, pa, pb = _windows(idx)
        for model, c in [("Hornsea 1 alone (DiD)", None), ("triple difference", ct)]:
            e, pl = boot(h1, c, A, B, n=500), boot(h1, c, pa, pb, n=500)
            rows.append({**row(f"{name}, {model}", e), "availability": name, "model": model,
                         "placebo_pp": round(100 * pl[0], 1), "placebo_lo": round(100 * pl[1], 1),
                         "placebo_hi": round(100 * pl[2], 1)})
    return pd.DataFrame(rows)


def curve_validation(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for f in FARMS:
        for fit, test in [(("2020-01-01", "2021-01-01"), ("2021-01-01", "2021-12-01")),
                          (("2021-01-01", "2021-12-01"), ("2020-01-01", "2021-01-01"))]:
            h = prepare(p, f, fit, H["upwind"])
            t = h[(h.time >= test[0]) & (h.time < test[1])]
            e = t.cf - t.exp
            rows.append({"farm": f, "fit": fit[0][:4], "test": test[0][:4], "hours": len(t),
                         "bias_cf": round(e.mean(), 4), "mae_cf": round(e.abs().mean(), 4),
                         "rmse_cf": round(np.sqrt((e ** 2).mean()), 4)})
    h = prepare(p, H["farm"], H["pre"], H["upwind"])
    pre = h[(h.time >= H["pre"][0]) & (h.time < H["pre"][1])]
    cnt = pre.groupby(["sec", "wsb"]).size()
    cnt = cnt[(cnt.index.get_level_values(1) >= 5) & (cnt.index.get_level_values(1) <= 11)]
    print(f"Hornsea 1 pre curve at 5-11 m/s: {len(cnt)} cells, median {cnt.median():.0f} h, min {cnt.min()}")
    return pd.DataFrame(rows)


def filters(p: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    q = p[(p.time >= "2020-01-01") & (p.time < "2026-11-01") & p.ws100.notna()].copy()
    full = q.groupby("farm").mel_ratio.transform(lambda v: v.quantile(0.95))
    steps = [("all hours", pd.Series(True, index=q.index)), ("complete half-hours", q.n_hh == 2),
             ("no SO instruction", q.instr_hh == 0), ("no export-circuit outage", q.unit_out_hh == 0),
             ("no negative price", q.neg_hh == 0),
             ("not whole farm down", ~((q.mwh / q.capacity_mw < 0.02) & (q.ws100 >= 6))),
             ("declared availability >= 50 %", (q.mel_ratio / full).fillna(1) >= 0.5)]
    keep = pd.Series(True, index=q.index)
    rows = []
    for name, cond in steps:
        keep &= cond
        rows.append(pd.Series(q[keep].groupby("farm").size(), name=name))
    t = pd.DataFrame(rows).T
    t["clean_share"] = (t.iloc[:, -1] / t.iloc[:, 0]).round(3)
    q["clean"] = keep
    q["sec"] = ((q.wd100 + 15) // 30 % 12 * 30).astype(int)
    q["band"] = pd.cut(q.ws100, [0, 5, 7, 9, 11, 13, 40])
    w = []
    for f in [H["farm"], C.MORAY["farm"]]:
        x = q[q.farm == f]
        for by, lab in [("sec", "dir"), ("band", "ws")]:
            a = x.groupby(by, observed=True).size() / len(x)
            b = x[x.clean].groupby(by, observed=True).size() / x.clean.sum()
            w.append(pd.DataFrame({"farm": f, "bin": [f"{lab} {i}" for i in a.index], "share_all": a.round(3).values,
                                   "share_clean": b.reindex(a.index).round(3).values}))
    return t, pd.concat(w)


def synthetic_control(T: dict) -> pd.DataFrame:
    """Weights w >= 0, sum 1, over the controls minimise the squared pre-period difference of the monthly gap;
    placebo-in-space: each control treated in turn with the others as donors."""
    def monthly(w):
        m = w.groupby(w.index.to_period("M")).sum()
        return 100 * (m[("cfw", "up")] / m[("expw", "up")] - m[("cfw", "other")] / m[("expw", "other")])
    gap = pd.DataFrame({f: monthly(T[f]) for f in FARMS})
    pre = (pd.Period(H["pre"][0], "M"), pd.Period("2021-11", "M"))
    post = (pd.Period(H["post"][0], "M"), pd.Period("2025-12", "M"))
    rows = []
    for treated in FARMS:
        donors = [f for f in C.CONTROLS if f != treated]
        g = gap[[treated] + donors].dropna()
        gp = g[(g.index >= pre[0]) & (g.index <= pre[1])]
        k = len(donors)
        res = minimize(lambda w: ((gp[treated].values - gp[donors].values @ w) ** 2).sum(), np.full(k, 1 / k),
                       bounds=[(0, 1)] * k, constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}], method="SLSQP")
        d = pd.Series(g[treated].values - g[donors].values @ res.x, index=g.index)
        dpre, dpost = d[gp.index], d[(d.index >= post[0]) & (d.index <= post[1])]
        rows.append({"treated": treated, "weights": "; ".join(f"{d} {w:.3f}" for d, w in zip(donors, res.x) if w >= 0.0005),
                     "effect_pp": round(dpost.mean(), 1), "pre_rmspe": round(np.sqrt((dpre ** 2).mean()), 1),
                     "post_rmspe": round(np.sqrt((dpost ** 2).mean()), 1)})
    t = pd.DataFrame(rows)
    t["ratio_post_pre"] = (t.post_rmspe / t.pre_rmspe).round(2)
    return t


def hour_subsamples(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for lab, k in [("all hours", None), ("hours 0, 3, 6, ...", 0), ("hours 1, 4, 7, ...", 1), ("hours 2, 5, 8, ...", 2)]:
        q = p if k is None else p[p.time.dt.hour % 3 == k]
        T = weekly_tables(q, FARMS, H["pre"], H["upwind"])
        h1 = T[H["farm"]]
        A, B, _, _ = _windows(h1.index)
        rows.append(row(lab, boot(h1, pool(T, C.CONTROLS, h1.index), A, B, n=500)))
    return pd.DataFrame(rows)


def main() -> None:
    p = pd.read_parquet(C.PANEL)
    T = weekly_tables(p, FARMS, H["pre"], H["upwind"])
    out = {"robustness_controls": controls(T), "robustness_availability": availability(p),
           "curve_validation": curve_validation(p), "synthetic_control": synthetic_control(T),
           "hour_subsamples": hour_subsamples(p)}
    out["filters"], out["filters_wind_climate"] = filters(p)
    for name, df in out.items():
        df.to_csv(C.RESULTS / f"{name}.csv", index=name == "filters")
        print(f"\n== {name}\n", df.to_string(index=name == "filters"))


if __name__ == "__main__":
    main()
