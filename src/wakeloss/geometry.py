"""Geometric wake exposure from the as-built layouts.

Layout: config/hornsea_layout_digitised.csv, turbine positions digitised from Figure 1.1 of the Morgan
Generation Assets Annex 4.1 (S_D5_4.1, January 2025; as-built positions). 171 of 174 Hornsea 1 turbines
(56 / 57 / 58 in the west / centre / east sub-arrays) and 161 of 165 Hornsea 2 turbines were recovered; median
spacing 1.26-1.28 km; closest Hornsea 1 - Hornsea 2 pair 1 146 m against 1 157 m stated in the source.

Exposure of turbine p to wind FROM direction theta = sum over upstream turbines q of
    exp(-d / L) * exp(-0.5 * (bearing(p -> q) - theta)^2 / sigma^2),
L = 10 km (far-wake decay offshore), sigma = 6 degrees (wake width plus direction scatter). A geometric index,
not a wake model: it says from which directions, and how closely, each part of a farm can be shaded.
"""
import numpy as np
import pandas as pd

from . import config as C, valuation as V
from .estimators import block_boot, windows
from .expected import prepare

L_M, SIGMA = 10_000.0, 6.0


def layout() -> pd.DataFrame:
    return pd.read_csv(C.LAYOUT)


def _index(target: np.ndarray, source: np.ndarray, theta: float) -> np.ndarray:
    out = np.zeros(len(target))
    for i, (x, y) in enumerate(target):
        dx, dy = source[:, 0] - x, source[:, 1] - y
        d = np.hypot(dx, dy)
        m = d > 1                                                   # not the turbine itself
        diff = (np.degrees(np.arctan2(dx[m], dy[m])) % 360 - theta + 180) % 360 - 180
        out[i] = (np.exp(-d[m] / L_M) * np.exp(-0.5 * (diff / SIGMA) ** 2)).sum()
    return out


def exposure(step: int = 5) -> pd.DataFrame:
    """Exposure of Hornsea 1 (by sub-array and farm mean) to Hornsea 2, by direction the wind comes from."""
    lay = layout()
    h1 = lay[lay.farm == "hornsea1"]
    q = lay[lay.farm == "hornsea2"][["x_m", "y_m"]].values
    rows = []
    for th in range(0, 360, step):
        e = pd.Series(_index(h1[["x_m", "y_m"]].values, q, th), index=h1.index)
        for s, g in e.groupby(h1.sub_array):
            rows.append({"dir_from": th, "sub_array": s, "exposure": g.mean()})
        rows.append({"dir_from": th, "sub_array": "farm", "exposure": e.mean()})
    return pd.DataFrame(rows)


def internal_exposure(step: int = 10) -> pd.DataFrame:
    """Shading of each Hornsea 1 sub-array by the other Hornsea 1 turbines (its own internal wake)."""
    h1 = layout().query("farm == 'hornsea1'").reset_index(drop=True)
    xy = h1[["x_m", "y_m"]].values
    rows = []
    for th in range(0, 360, step):
        g = pd.Series(_index(xy, xy, th)).groupby(h1.sub_array).mean()
        rows += [{"dir_from": th, "sub_array": s, "exposure": g[s]} for s in g.index]
    return pd.DataFrame(rows)


def interpolator(ex: pd.DataFrame, part: str = "farm"):
    """Function wind-direction array -> exposure index (linear, circular)."""
    c = ex[ex.sub_array == part].set_index("dir_from").exposure.sort_index()
    ang, val = np.r_[c.index.values, 360], np.r_[c.values, c.values[0]]
    return lambda wd: np.interp(np.asarray(wd) % 360, ang, val)


def smooth3(v) -> np.ndarray:
    """Circular 3-bin running mean."""
    v = np.asarray(v, float)
    return (np.roll(v, 1) + v + np.roll(v, -1)) / 3


def exposure_slope(p: pd.DataFrame, hours_per_row: int = 1, rng=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The exposure index as a continuous treatment. For each clean 5-11 m/s hour, E = farm exposure at the
    hour's wind direction (optionally rotated by the -10 degree offset from the calibration). Slope of
    actual/expected on E (weighted by expected output), post minus pre, at Hornsea 1, minus the same at the
    pooled controls evaluated with Hornsea 1's exposure curve. Energy = -slope x expected energy x E summed over
    2023-2025 non-instructed 5-11 m/s hours. hours_per_row = 3 for the 3-hourly CERRA sample."""
    H = C.HORNSEA
    farms = [H["farm"]] + C.CONTROLS
    E_of = interpolator(exposure())
    p = p[p.time < C.VALUATION_YEARS[1]]
    hh = {f: prepare(p, f, H["pre"], H["upwind"]) for f in farms}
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
        tabs = {f: suff(hh[f], rot) for f in farms}
        idx = tabs[H["farm"]].index
        tabs = {f: t.reindex(idx, fill_value=0) for f, t in tabs.items()}
        ct = sum(tabs[f] for f in C.CONTROLS)
        A, B = windows(idx, *H["pre"]), windows(idx, H["post"][0], C.VALUATION_YEARS[1])
        expE = hours_per_row * (hc.loss_pt.values * E_of(hc.wd100.values + rot)).sum() / 3 / 1e3
        for ctrl in (True, False):
            def stat(a, b, ctrl=ctrl):
                d1 = slope(tabs[H["farm"]].loc[b]) - slope(tabs[H["farm"]].loc[a])
                return d1 - (slope(ct.loc[b]) - slope(ct.loc[a])) if ctrl else d1
            pt, lo, hi = block_boot(stat, A, B, n=500, rng=rng or np.random.default_rng(2026))
            rows.append({"rotation_deg": rot, "controls": "five" if ctrl else "none",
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
            resid.append({"rotation_deg": rot, "sector": sec, "exposure": round(Es, 2),
                          "observed_change_pp": round(100 * obs, 1), "fitted_pp": round(100 * beta * (Es - Ebar), 1)})
    return pd.DataFrame(rows), pd.DataFrame(resid)
