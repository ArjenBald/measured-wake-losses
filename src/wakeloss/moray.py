"""Moray East after Moray West: the neighbour's hour-by-hour 'dose' and the dose-response slope.

Dose from Moray West's own metered output (B1610):
    dose     = Moray West output / its potential output at its own ERA5 wind (curtailed turbines pitch out and
               shed thrust, so this tracks wake strength, not just presence)
    dose_mel = Moray West declared availability (MEL) relative to its full level: commissioning and outages,
               not curtailment
The potential curve is Moray West's mean CF by 0.5 m/s bin in its clean, fully available hours from 2025-04.
Slope: Moray East actual/expected regressed on dose (weighted by expected output) in the exposure sectors and
in the others; effect = slope_up - slope_other, in pp per fully running Moray West.
"""
import numpy as np
import pandas as pd

from . import config as C

M = C.MORAY
MW_START = M["ramp"][0]


def mw_dose(p: pd.DataFrame) -> pd.DataFrame:
    w = p[p.farm == M["neighbour"]].dropna(subset=["ws100"]).copy()
    w["cf"] = w.mwh / w.capacity_mw
    w["wsb"] = (w.ws100 * 2).round() / 2
    full = w.loc[w.time >= M["post"][0], "mel_ratio"].quantile(0.95)
    clean = w[(w.time >= M["post"][0]) & (w.n_hh == 2) & (w.instr_hh == 0) & (w.unit_out_hh == 0)
              & (w.neg_hh == 0) & (w.mel_ratio >= 0.95 * full)]
    curve = clean.groupby("wsb").cf.agg(["mean", "size"])
    curve = curve[curve["size"] >= 10]["mean"].reindex(np.arange(0, 30.5, 0.5)).interpolate(limit_area="inside")
    w["pot"] = curve.reindex(w.wsb).values
    w = w[w.pot >= 0.05]
    w["dose"] = (w.cf / w.pot).clip(0, 1.2)
    w["dose_mel"] = (w.mel_ratio / full).clip(0, 1.0)
    return w[["time", "dose", "dose_mel", "instr_hh"]].rename(columns={"instr_hh": "mw_instr"})


def _slope(d: pd.DataFrame, x: str) -> float:
    w = np.sqrt(d.exp.values)
    X = np.column_stack([np.ones(len(d)), d[x].values])
    return np.linalg.lstsq(X * w[:, None], (d.cf / d.exp).values * w, rcond=None)[0][1]


def effect(d: pd.DataFrame, x: str) -> tuple:
    up, ot = _slope(d[d.grp == "up"], x), _slope(d[d.grp == "other"], x)
    return up, ot, up - ot


def dose_boot(d: pd.DataFrame, x: str, n: int = 500, weeks: int = 2, rng=None) -> dict:
    """Slopes and effect with a moving-block bootstrap over 2-week blocks of calendar weeks."""
    rng = rng or np.random.default_rng(2026)
    d = d.reset_index(drop=True)
    ws = d.week.dt.start_time
    blk = ((ws - ws.min()).dt.days // (7 * weeks)).values
    groups = {b: np.where(blk == b)[0] for b in np.unique(blk)}
    keys = np.array(list(groups))
    up, ot, eff = effect(d, x)
    draws = np.array([effect(d.iloc[np.concatenate([groups[k] for k in rng.choice(keys, len(keys))])], x)
                      for _ in range(n)])
    lo, hi = np.percentile(draws[:, 2], [2.5, 97.5])
    return {"slope_up_pp": round(100 * up, 1), "slope_other_pp": round(100 * ot, 1),
            "effect_pp_per_full_MW": round(100 * eff, 1), "ci95_lo": round(100 * lo, 1),
            "ci95_hi": round(100 * hi, 1), "hours": len(d)}
