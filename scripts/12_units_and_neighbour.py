"""Hornsea 1 by unit, and Hornsea 1 when Hornsea 2 is held down.

    python scripts/12_units_and_neighbour.py
      -> results/units_vs_farm.csv        each of the three Hornsea 1 units (own pre curve), with and without the
                                          five controls, and the farm as the sum of the units on the same hours
         results/h2_outage_matched.csv    upwind hours with Hornsea 2 held down (export circuit out, or SO
                                          instruction) vs matched hours with Hornsea 2 normal
         results/h2_events.csv            short-window event study around Hornsea 2 status changes (flags)
         results/h2_events_deficit.csv    the same with events defined by Hornsea 2's output deficit

Units: each unit gets its own sector x 0.5 m/s pre curve; hours where that unit is down (CF < 0.02 at >= 6 m/s)
drop out for all three, so the units and their sum use the same hours. Energy: the unit's share of the farm's
expected energy in upwind 5-11 m/s hours, 2023-2025 (src/wakeloss/valuation.py), times its relative change.
Matched hours: same 30-degree sector, 0.5 m/s bin, quarter and stability class; bootstrap over days.
Events: Hornsea 2 held down for a non-weather reason (instruction curtailing >= 20 % of capacity, or one export
circuit at zero while its siblings run); onset = first hour of >= 2 treated hours after >= 3 untreated, end =
the reverse. Outcome: Hornsea 1 actual/expected, hours +0..+2 minus -3..-1; ends sign-flipped and pooled.
Events are split by the wind direction at the event: exposed 240-330 (Hornsea 2 upwind) and unexposed 60-210.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C, panel, valuation as V  # noqa: E402
from wakeloss.estimators import boot, pool, weekly_tables, windows  # noqa: E402
from wakeloss.expected import prepare  # noqa: E402

H = C.HORNSEA
UNITS = ["T_HOWAO-1", "T_HOWAO-2", "T_HOWAO-3"]
UNIT_CAP = 400.0
H2_CAP = 1320.0
EV_START, EV_END = H["post"][0], "2026-11-01"
rng = np.random.default_rng(2026)


def unit_panel(p: pd.DataFrame) -> pd.DataFrame:
    """Hourly capacity factor of each Hornsea 1 unit with the farm's weather and flags."""
    m = panel.metered()
    m = m[m.bmUnit.isin(UNITS)].merge(panel.instructed(), on=["bmUnit", "t_end"], how="left")
    m["time"] = (m.t_end - pd.Timedelta("15min")).dt.round("h")
    w = m.pivot_table(index="time", columns="bmUnit", values="quantity", aggfunc="sum") / UNIT_CAP
    n = m.pivot_table(index="time", columns="bmUnit", values="quantity", aggfunc="size")
    ins = m.groupby("time").instr.max().fillna(0)
    f = p[p.farm == H["farm"]].set_index("time")[["ws100", "wd100", "neg_hh", "mel_ratio", "unit_out_hh"]]
    d = w[(n == 2).all(axis=1)].join(f, how="inner")
    d = d[(ins.reindex(d.index) == 0) & (d.neg_hh == 0)].dropna(subset=["ws100"])
    d["sec"] = ((d.wd100 + 15) // 30 % 12 * 30).astype(int)
    d["wsb"] = (d.ws100 * 2).round() / 2
    d["grp"] = np.where(d.sec.isin(H["upwind"]), "up", "other")
    return d


def units(p: pd.DataFrame) -> pd.DataFrame:
    d = unit_panel(p)
    pre = (d.index >= H["pre"][0]) & (d.index < H["pre"][1])
    ok_all = np.ones(len(d), bool)
    x = d.copy()
    for u in UNITS:
        ok = ~((d[u] < 0.02) & (d.ws100 >= 6))
        ok_all &= ok.values
        c = d[pre & ok].groupby(["sec", "wsb"])[u].agg(["mean", "size"])
        mm = c.reindex(pd.MultiIndex.from_frame(d[["sec", "wsb"]]))
        x[f"exp_{u}"] = np.where(mm["size"].values >= 5, mm["mean"].values, np.nan)
    x = x[ok_all & (x.ws100 >= C.WS[0]) & (x.ws100 <= C.WS[1])].dropna(subset=[f"exp_{u}" for u in UNITS])
    x["act_farm"] = x[UNITS].sum(axis=1)
    x["exp_farm"] = x[[f"exp_{u}" for u in UNITS]].sum(axis=1)
    x["week"] = x.index.to_period("W")
    series = {**{u: (u, f"exp_{u}") for u in UNITS}, "farm (sum of units)": ("act_farm", "exp_farm")}
    tabs = {}
    for k, (a, e) in series.items():
        t = x.groupby(["week", "grp"])[[a, e]].sum().unstack(fill_value=0)
        t.columns = pd.MultiIndex.from_tuples([("cfw" if c0 == a else "expw", c1) for c0, c1 in t.columns])
        t.index = t.index.start_time
        tabs[k] = t
    idx = tabs["farm (sum of units)"].index
    T = weekly_tables(p, C.CONTROLS, H["pre"], H["upwind"])
    ct = pool(T, C.CONTROLS, idx)
    A, B = windows(idx, *H["pre"]), windows(idx, *H["post"])
    E = V.hourly_loss(p, H, (-1.0, -1.0, -1.0))
    E_farm = E[E.year.between(2023, 2025)].loss_pt.sum() / 3 / 1e3       # GWh/yr expected, upwind 5-11 m/s
    y = x[(x.index >= C.VALUATION_YEARS[0]) & (x.index < C.VALUATION_YEARS[1]) & (x.grp == "up")]
    share = {u: y[f"exp_{u}"].sum() / y.exp_farm.sum() for u in UNITS}
    rows = []
    for k, t in tabs.items():
        t = t.reindex(idx, fill_value=0)
        for name, c in [("five controls", ct), ("none", None)]:
            pt, lo, hi = boot(t, c, A, B, rng=rng)
            e = E_farm * share.get(k, 1.0)
            rows.append({"series": k, "controls": name, "change_pp": round(100 * pt, 1),
                         "ci95_lo": round(100 * lo, 1), "ci95_hi": round(100 * hi, 1),
                         "upwind_expected_GWh": round(e, 0), "loss_GWh": round(-pt * e, 1),
                         "loss_GWh_lo": round(-hi * e, 1), "loss_GWh_hi": round(-lo * e, 1)})
    out = pd.DataFrame(rows)
    out.to_csv(C.RESULTS / "units_vs_farm.csv", index=False)
    print(out.to_string(index=False))
    print("sum of unit losses:", out[out.series.isin(UNITS)].groupby("controls").loss_GWh.sum().round(1).to_dict(),
          "| hours:", len(x))
    return out


def matched(p: pd.DataFrame) -> pd.DataFrame:
    h = prepare(p, H["farm"], H["pre"], H["upwind"])
    h = h[(h.time >= H["post"][0]) & (h.time < EV_END) & (h.grp == "up")].copy()
    h2 = p[p.farm == H["neighbour"]][["time", "instr_hh", "unit_out_hh"]].rename(
        columns={"instr_hh": "h2_instr", "unit_out_hh": "h2_out"})
    h = h.merge(h2, on="time", how="left")
    h["stab"] = pd.cut(h.dT_air_sea, [-99, -1, 0.5, 99], labels=["unstable", "neutral", "stable"]).astype(str)
    h["q"] = h.time.dt.quarter
    h["r"] = h.cf / h.exp
    h["state"] = np.where(h.h2_out > 0, "H2 one export circuit down",
                          np.where(h.h2_instr > 0, "H2 instructed down by SO", "normal"))
    key = ["sec", "wsb", "q", "stab"]
    ref = h[h.state == "normal"].groupby(key).agg(r_ref=("r", "mean"), n_ref=("r", "size")).reset_index()
    rows = []
    for st in ["H2 one export circuit down", "H2 instructed down by SO"]:
        t = h[h.state == st].merge(ref, on=key, how="inner")
        t = t[t.n_ref >= 3].assign(d=lambda z: z.r - z.r_ref)
        days = t.time.dt.date
        ud = days.unique()
        grp = {k: t.d[days == k].values for k in ud}
        dr = [np.concatenate([grp[k] for k in rng.choice(ud, len(ud))]).mean() for _ in range(C.N_BOOT)]
        lo, hi = np.percentile(dr, [2.5, 97.5])
        rows.append({"state": st, "hours_total": int((h.state == st).sum()), "hours_matched": len(t),
                     "days": len(ud), "ratio_state": round(t.r.mean(), 3),
                     "ratio_matched_normal": round(t.r_ref.mean(), 3), "difference": round(t.d.mean(), 3),
                     "ci95_lo": round(lo, 3), "ci95_hi": round(hi, 3)})
    r = pd.DataFrame(rows)
    r.to_csv(C.RESULTS / "h2_outage_matched.csv", index=False)
    print(r.to_string(index=False))
    return r


def _direction_group(w: float) -> str:
    return "exposed (240-330)" if 240 <= w <= 330 else ("unexposed (60-210)" if 60 <= w <= 210 else "other")


def _window(s: pd.Series, t0, before: bool) -> pd.Series:
    start = t0 - pd.Timedelta(hours=3) if before else t0
    return s.reindex(pd.date_range(start, periods=3, freq="h"))


def _h1_ratio(p: pd.DataFrame) -> pd.Series:
    h1 = prepare(p, H["farm"], H["pre"], H["upwind"]).set_index("time")
    return h1.cf / h1.exp


def _boot_mean(x: np.ndarray, n: int = 2000) -> tuple:
    bs = [rng.choice(x, len(x)).mean() for _ in range(n)]
    return tuple(np.percentile(bs, [2.5, 97.5]))


def flag_events(p: pd.DataFrame) -> pd.DataFrame:
    r1 = _h1_ratio(p)
    wd = p[p.farm == H["farm"]].set_index("time").wd100
    h = p[(p.farm == H["neighbour"]) & (p.time >= EV_START) & (p.time < EV_END)].set_index("time").sort_index()
    h = h.reindex(pd.date_range(EV_START, EV_END, freq="h", inclusive="left"))
    flags = {"SO instruction": ((h.instr_hh > 0) & (h.curt_mwh >= 0.2 * H2_CAP)).values,
             "circuit outage": (h.unit_out_hh > 0).values}
    cf2 = h.mwh / H2_CAP
    t = h.index
    rows = []
    for kind, f in flags.items():
        for i in range(3, len(f) - 3):
            on = f[i] and f[i + 1] and not f[i - 3:i].any()
            off = (not f[i]) and f[i - 2:i].all() and not f[i:i + 3].any()
            for edge, hit in (("onset", on), ("end", off)):
                if not hit:
                    continue
                t0 = t[i]
                b, a = _window(r1, t0, True).dropna(), _window(r1, t0, False).dropna()
                ok = len(b) >= 2 and len(a) >= 2
                ch = a.mean() - b.mean() if ok else np.nan
                rows.append({"kind": kind, "edge": edge, "time": t0, "group": _direction_group(wd.get(t0, np.nan)),
                             "valid": ok, "h1_change": ch, "h1_change_signed": ch if edge == "onset" else -ch,
                             "h2_cf_change": _window(cf2, t0, False).mean() - _window(cf2, t0, True).mean()})
    ev = pd.DataFrame(rows)
    summ = []
    for kind in ["SO instruction", "circuit outage", "both"]:
        for grp in ["exposed (240-330)", "unexposed (60-210)"]:
            for edge in ["onset", "end", "pooled (end sign-flipped)"]:
                d = ev[ev.valid & (ev.group == grp)]
                d = d if kind == "both" else d[d.kind == kind]
                pooled = edge.startswith("pooled")
                d = d if pooled else d[d.edge == edge]
                x = (d.h1_change_signed if pooled else d.h1_change).values
                if len(x) < 3:
                    continue
                lo, hi = _boot_mean(x)
                summ.append({"kind": kind, "group": grp, "edge": edge, "events": len(x),
                             "h1_change_pp": round(100 * x.mean(), 1), "ci95_lo": round(100 * lo, 1),
                             "ci95_hi": round(100 * hi, 1), "h2_cf_change_pp": round(100 * d.h2_cf_change.mean(), 1)})
    s = pd.DataFrame(summ)
    s.to_csv(C.RESULTS / "h2_events.csv", index=False)
    print(f"flag events found {len(ev)}, valid {int(ev.valid.sum())}")
    print(s.to_string(index=False))
    return s


def deficit_events(p: pd.DataFrame) -> pd.DataFrame:
    """Events defined by Hornsea 2's output deficit against its own curve (fitted on its clean, fully available
    post-event hours): onset = deficit < 10 % of capacity over the 3 hours before and > 25 % over the 3 hours
    from the event, with a flag in those hours; end = the reverse. Most flagged hours barely move Hornsea 2."""
    r1 = _h1_ratio(p)
    wd = p[p.farm == H["farm"]].set_index("time").wd100
    h = p[(p.farm == H["neighbour"]) & (p.time >= EV_START) & (p.time < EV_END)].set_index("time").sort_index()
    h["cf"] = h.mwh / H2_CAP
    h["wsb"] = (h.ws100 * 2).round() / 2
    clean = h[(h.instr_hh == 0) & (h.unit_out_hh == 0) & (h.n_hh == 2) & (h.mel_ratio >= 0.95)]
    curve = clean.groupby("wsb").cf.median()
    h["deficit"] = curve.reindex(h.wsb).values * h.mel_ratio.clip(upper=1).fillna(1) - h.cf
    h = h.reindex(pd.date_range(EV_START, EV_END, freq="h", inclusive="left"))
    dfc = h.deficit.values
    flag = ((h.instr_hh > 0) | (h.unit_out_hh > 0)).values
    t = h.index
    rows = []
    for i in range(3, len(t) - 3):
        if np.isnan(dfc[i - 1:i + 3]).any():
            continue
        on = np.nanmean(dfc[i - 3:i]) < 0.10 and dfc[i:i + 3].mean() > 0.25 and flag[i:i + 3].any()
        off = np.nanmean(dfc[i - 3:i]) > 0.25 and dfc[i:i + 3].mean() < 0.10 and flag[i - 3:i].any()
        if not (on or off):
            continue
        t0 = t[i]
        b, a = _window(r1, t0, True).dropna(), _window(r1, t0, False).dropna()
        if len(b) < 2 or len(a) < 2:
            continue
        sgn = 1 if on else -1
        rows.append({"time": t0, "edge": "onset" if on else "end", "group": _direction_group(wd.get(t0, np.nan)),
                     "h1_change_signed": sgn * (a.mean() - b.mean()),
                     "h2_deficit_change": sgn * (np.nanmean(dfc[i:i + 3]) - np.nanmean(dfc[i - 3:i]))})
    ev = pd.DataFrame(rows)
    out = []
    for grp in ["exposed (240-330)", "unexposed (60-210)"]:
        x = ev[ev.group == grp]
        lo, hi = _boot_mean(x.h1_change_signed.values) if len(x) >= 3 else (np.nan, np.nan)
        out.append({"group": grp, "events": len(x), "onsets": int((x.edge == "onset").sum()),
                    "h1_change_pp": round(100 * x.h1_change_signed.mean(), 1), "ci95_lo": round(100 * lo, 1),
                    "ci95_hi": round(100 * hi, 1),
                    "h2_deficit_change_pp_of_capacity": round(100 * x.h2_deficit_change.mean(), 1)})
    xe = ev[ev.group == "exposed (240-330)"].h1_change_signed.values
    xu = ev[ev.group == "unexposed (60-210)"].h1_change_signed.values
    if len(xe) >= 3 and len(xu) >= 3:
        bs = [rng.choice(xe, len(xe)).mean() - rng.choice(xu, len(xu)).mean() for _ in range(2000)]
        out.append({"group": "exposed minus unexposed", "events": len(xe) + len(xu),
                    "h1_change_pp": round(100 * (xe.mean() - xu.mean()), 1),
                    "ci95_lo": round(100 * np.percentile(bs, 2.5), 1), "ci95_hi": round(100 * np.percentile(bs, 97.5), 1)})
    o = pd.DataFrame(out)
    o.to_csv(C.RESULTS / "h2_events_deficit.csv", index=False)
    print(o.to_string(index=False))
    return o


def main() -> None:
    p = pd.read_parquet(C.PANEL)
    steps = sys.argv[1:] or ["units", "matched", "events", "deficit"]
    for s in steps:
        print(f"\n== {s}")
        {"units": units, "matched": matched, "events": flag_events, "deficit": deficit_events}[s](p)


if __name__ == "__main__":
    main()
