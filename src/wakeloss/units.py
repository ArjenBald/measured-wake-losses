"""Hornsea 1 by BM unit: T_HOWAO-1/-2/-3, 400 MW each (west, centre and east sub-arrays; the mapping of units to
sub-arrays is inferred from the layout and each unit's pre-event internal-wake pattern)."""
import numpy as np
import pandas as pd

from . import config as C, panel

UNITS = ["T_HOWAO-1", "T_HOWAO-2", "T_HOWAO-3"]
SUB_ARRAY = {"west": "T_HOWAO-1", "centre": "T_HOWAO-2", "east": "T_HOWAO-3"}
UNIT_CAP = 400.0


def unit_panel(p: pd.DataFrame, upwind=C.HORNSEA["upwind"]) -> pd.DataFrame:
    """Hourly capacity factor of each unit (complete, non-instructed, non-negative-price hours) with the farm's
    weather, sector, 0.5 m/s bin and exposure group."""
    m = panel.metered()
    m = m[m.bmUnit.isin(UNITS)].merge(panel.instructed(), on=["bmUnit", "t_end"], how="left")
    m["time"] = (m.t_end - pd.Timedelta("15min")).dt.round("h")
    w = m.pivot_table(index="time", columns="bmUnit", values="quantity", aggfunc="sum") / UNIT_CAP
    n = m.pivot_table(index="time", columns="bmUnit", values="quantity", aggfunc="size")
    ins = m.groupby("time").instr.max().fillna(0)
    f = p[p.farm == "hornsea1"].set_index("time")[["ws100", "wd100", "neg_hh", "mel_ratio", "unit_out_hh"]]
    d = w[(n == 2).all(axis=1)].join(f, how="inner")
    d = d[(ins.reindex(d.index) == 0) & (d.neg_hh == 0)].dropna(subset=["ws100"])
    d["sec"] = ((d.wd100 + 15) // 30 % 12 * 30).astype(int)
    d["wsb"] = (d.ws100 * 2).round() / 2
    d["grp"] = np.where(d.sec.isin(upwind), "up", "other")
    return d


def unit_expected(d: pd.DataFrame, unit: str, pre: tuple = C.HORNSEA["pre"]) -> pd.DataFrame:
    """The unit's own sector x 0.5 m/s pre curve applied to every hour; hours where the unit is down
    (CF < 0.02 at >= 6 m/s) are flagged ok=False. Returns d with columns act, exp, ok."""
    ok = ~((d[unit] < 0.02) & (d.ws100 >= 6))
    pre_m = (d.index >= pre[0]) & (d.index < pre[1])
    c = d[pre_m & ok].groupby(["sec", "wsb"])[unit].agg(["mean", "size"])
    mm = c.reindex(pd.MultiIndex.from_frame(d[["sec", "wsb"]]))
    return d.assign(act=d[unit], exp=np.where(mm["size"].values >= 5, mm["mean"].values, np.nan), ok=ok.values)
