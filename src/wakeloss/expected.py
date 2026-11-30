"""Expected output: what a farm would have produced from the same wind, before its neighbour existed.

An empirical power curve per 30-degree sector x 0.5 m/s bin is fitted on the farm's own pre-event hours and
applied to every hour. Reanalysis winds contain no wind farms, so the expectation carries no neighbour wake;
the sector dimension keeps the farm's own internal wakes and siting effects in the expectation.
"""
import numpy as np
import pandas as pd

from . import config as C


def availability_proxy(h: pd.DataFrame, pre: tuple) -> pd.Series:
    """Quarterly availability proxy: mean CF at 14-20 m/s (above rated, so output depends only on how many
    turbines are available) relative to the pre-window mean; quarters with < 30 such hours get 1."""
    hi = h[(h.ws100 >= 14) & (h.ws100 <= 20)]
    q = hi.groupby(hi.time.dt.to_period("Q")).cf.agg(["mean", "size"])
    base = hi[(hi.time >= pre[0]) & (hi.time < pre[1])].cf.mean()
    return (q["mean"] / base).where(q["size"] >= 30, 1.0)


def prepare(p: pd.DataFrame, farm: str, pre: tuple, upwind: list, ws: tuple = C.WS,
            availability: str | None = "mel") -> pd.DataFrame:
    """Clean hours of one farm with actual and expected capacity factor.

    Clean = both half-hours present, no system-operator instruction, no export-circuit outage, no negative
    price, no whole-farm outage at a production wind speed, and (with MEL) declared availability at least
    half the farm's usual level. availability: "mel" (declared maximum export limit, the default),
    "proxy" (quarterly high-wind proxy) or None.
    Returns hourly rows within the wind-speed band with columns cf, exp, avail, sec, wsb, grp, week, month.
    """
    h = p[(p.farm == farm) & (p.n_hh == 2) & (p.instr_hh == 0) & (p.unit_out_hh == 0) & (p.neg_hh == 0)]
    h = h.dropna(subset=["ws100"]).copy()
    h["cf"] = h.mwh / h.capacity_mw
    h = h[~((h.cf < 0.02) & (h.ws100 >= 6))]
    if availability == "mel" and h.mel_ratio.notna().mean() > 0.9:
        full = h.mel_ratio.quantile(0.95)
        h["avail"] = (h.mel_ratio / full).clip(upper=1.0)
        h = h[h.avail >= 0.5]
    elif availability:
        a = availability_proxy(h, pre)
        h["avail"] = h.time.dt.to_period("Q").map(a).fillna(1.0).values
    else:
        h["avail"] = 1.0
    h["wsb"] = (h.ws100 * 2).round() / 2
    h["sec"] = ((h.wd100 + 15) // 30 % 12 * 30).astype(int)
    pre_h = h[(h.time >= pre[0]) & (h.time < pre[1])].assign(cfn=lambda d: d.cf / d.avail)
    by_sec = pre_h.groupby(["sec", "wsb"]).cfn.agg(["mean", "size"])
    overall = pre_h.groupby("wsb").cfn.mean()
    m = by_sec.reindex(pd.MultiIndex.from_frame(h[["sec", "wsb"]]))
    h["exp"] = np.where(m["size"].values >= 5, m["mean"].values, overall.reindex(h.wsb).values) * h.avail
    h = h[(h.ws100 >= ws[0]) & (h.ws100 <= ws[1])].dropna(subset=["exp"])
    h["grp"] = np.where(h.sec.isin(upwind), "up", "other")
    h["week"] = h.time.dt.to_period("W")
    h["month"] = h.time.dt.to_period("M")
    return h


def with_wind(p: pd.DataFrame, cerra: pd.DataFrame, speed: str = "cerra", direction: str = "cerra") -> pd.DataFrame:
    """Panel restricted to the CERRA analysis hours, with speed and/or direction taken from CERRA."""
    q = p.merge(cerra, on=["farm", "time"], how="inner")
    if speed == "cerra":
        q["ws100"] = q.ws_c
    if direction == "cerra":
        q["wd100"] = q.wd_c
    return q
