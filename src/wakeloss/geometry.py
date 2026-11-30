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

from . import config as C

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
