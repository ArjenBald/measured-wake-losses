"""Engineering wake models of Hornsea 1 with and without Hornsea 2 (PyWake), on the digitised as-built layout,
weighted by the ERA5 wind climate at Hornsea 1 (2023-2025, 100 m).

Turbines: generic curves from rated power and rotor size (hub heights approximate)
  Hornsea 1: Siemens SWT-7.0-154, D 154 m, hub 113 m;  Hornsea 2: Siemens Gamesa SG 8.0-167 DD, D 167 m, hub 115 m.
Models: TurbOPark (Nygaard et al. 2022, built for long offshore cluster wakes) and Bastankhah & Porte-Agel
(2014) with the PyWake default wake expansion k = 0.0325, or k tied to turbulence intensity
(k = 0.38 TI + 0.004, Niayifar & Porte-Agel 2016).
"""
import io
import zipfile

import numpy as np
import pandas as pd
from py_wake.literature.gaussian_models import Bastankhah_PorteAgel_2014
from py_wake.literature.turbopark import Nygaard_2022
from py_wake.site import UniformSite
from py_wake.wind_turbines import WindTurbines
from py_wake.wind_turbines.generic_wind_turbines import GenericWindTurbine

from . import config as C
from .geometry import layout

WD = np.arange(0, 360, 5)
WS = np.arange(3, 26, 1.0)
TI = 0.06
HOURS = 8766
PARTS = ["west", "centre", "east"]


def era5_point(farm: str = "hornsea1") -> pd.DataFrame:
    z = zipfile.ZipFile(C.RAW / "era5" / "points" / f"{farm}.zip")
    return pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), parse_dates=["valid_time"])


def climate(years=C.VALUATION_YEARS) -> np.ndarray:
    """Joint frequency [wd 5-degree bin, ws 1 m/s bin] at 100 m, ERA5 Hornsea 1 point."""
    d = era5_point()
    d = d[(d.valid_time >= years[0]) & (d.valid_time < years[1])]
    ws = np.hypot(d.u100, d.v100)
    wd = np.degrees(np.arctan2(-d.u100, -d.v100)) % 360
    f = pd.DataFrame({"wd": (np.round(wd / 5) * 5) % 360, "ws": np.clip(np.round(ws), 3, 25)})
    p = f.groupby(["wd", "ws"]).size() / len(f)
    return p.unstack(fill_value=0).reindex(index=WD, columns=WS, fill_value=0).values


def models(ti: float = TI) -> tuple:
    wt1 = GenericWindTurbine("SWT-7.0-154", 154, 113, 7000, turbulence_intensity=ti)
    wt2 = GenericWindTurbine("SG-8.0-167", 167, 115, 8000, turbulence_intensity=ti)
    wts = WindTurbines.from_WindTurbine_lst([wt1, wt2])
    site = UniformSite(p_wd=[1], ti=ti)
    return wt1, {"bastankhah": Bastankhah_PorteAgel_2014(site, wts, k=0.0324555),
                 "bastankhah, k=0.38TI+0.004": Bastankhah_PorteAgel_2014(site, wts, k=0.38 * ti + 0.004),
                 "turbopark": Nygaard_2022(site, wts)}


def simulate(wfm) -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    """Power (W) of each Hornsea 1 turbine [wt, wd, ws] with Hornsea 2 present and alone, and the layout."""
    lay = layout()
    h1 = lay[lay.farm == "hornsea1"].reset_index(drop=True)
    h2 = lay[lay.farm == "hornsea2"].reset_index(drop=True)
    n1 = len(h1)
    x, y = np.r_[h1.x_m, h2.x_m], np.r_[h1.y_m, h2.y_m]
    types = np.r_[np.zeros(n1, int), np.ones(len(h2), int)]
    both = wfm(x, y, type=types, wd=WD, ws=WS).Power.values[:n1]
    alone = wfm(h1.x_m.values, h1.y_m.values, type=np.zeros(n1, int), wd=WD, ws=WS).Power.values
    return both, alone, h1


def aep(P: np.ndarray, clim: np.ndarray, idx=slice(None), ws_sel=slice(None)) -> float:
    """GWh/yr of the turbines idx over the wind-speed bins ws_sel."""
    return (P[idx][:, :, ws_sel].sum(axis=0) * clim[:, ws_sel]).sum() * HOURS / 1e9


def sector_gap(both: np.ndarray, alone: np.ndarray, clim: np.ndarray, up: list) -> float:
    """Modelled change of the exposure-sector gap at 5-11 m/s: (with/alone) in sectors `up` minus elsewhere."""
    sel = (WS >= C.WS[0]) & (WS <= C.WS[1])
    sec = ((WD + 15) // 30 % 12) * 30
    num = both[:, :, sel].sum(axis=0) * clim[:, sel]
    den = alone[:, :, sel].sum(axis=0) * clim[:, sel]
    m = np.isin(sec, up)
    return num[m].sum() / den[m].sum() - num[~m].sum() / den[~m].sum()


def directional(both: np.ndarray, alone: np.ndarray, clim: np.ndarray, h1: pd.DataFrame) -> pd.DataFrame:
    """Hornsea 1 output with / without Hornsea 2 at 5-11 m/s by 5-degree direction, farm and sub-arrays."""
    sel = (WS >= C.WS[0]) & (WS <= C.WS[1])
    w = clim[:, sel]
    rows = []
    for name, idx in [("farm", slice(None))] + [(s, (h1.sub_array == s).values) for s in PARTS]:
        b, a = both[idx][:, :, sel].sum(axis=0), alone[idx][:, :, sel].sum(axis=0)
        num, den = (b * w).sum(axis=1), (a * w).sum(axis=1)
        nu, du = b.mean(axis=1), a.mean(axis=1)
        for k, wd in enumerate(WD):
            rows.append({"part": name, "dir_from": wd, "ratio_climate_weighted": num[k] / den[k] if den[k] else np.nan,
                         "ratio_unweighted": nu[k] / du[k]})
    return pd.DataFrame(rows)
