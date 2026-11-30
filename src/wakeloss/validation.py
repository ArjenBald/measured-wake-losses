"""Check of the metered-output download against an independent copy: the Nøst (2025) Dryad set, 2020-2024.

Both sources are Elexon B1610 in MWh per half hour, time-stamped at the end of the half hour.
The Dryad files go to <data_dir>/raw/dryad/<Farm>.csv (doi:10.5061/dryad.w6m905qzk).
"""
import pandas as pd

from . import config as C

DRYAD = {  # Dryad file -> BM units
    "HornseaOne": ["T_HOWAO-1", "T_HOWAO-2", "T_HOWAO-3"],
    "HornseaTwo": ["T_HOWBO-1", "T_HOWBO-2", "T_HOWBO-3"],
    "MorayEast": ["T_MOWEO-1", "T_MOWEO-2", "T_MOWEO-3"],
    "Walney1": ["T_WLNYW-1"],
    "Walney2": ["T_WLNYO-2"],
    "WalneyExtension": ["T_WLNYO-3", "T_WLNYO-4"],
    "WestOfDuddonSands": ["T_WDNSO-1", "T_WDNSO-2"],
    "WestermostRough": ["T_WTMSO-1"],
    "HumberGateway": ["T_HMGTO-1", "T_HMGTO-2"],
}


def dryad_check() -> pd.DataFrame:
    units = sorted(u for us in DRYAD.values() for u in us)
    parts = []
    for f in sorted((C.RAW / "elexon/b1610").glob("202[0-4]-*.csv")):
        x = pd.read_csv(f, usecols=["bmUnit", "halfHourEndTime", "quantity"])
        parts.append(x[x.bmUnit.isin(units)])
    x = pd.concat(parts)
    x["t"] = pd.to_datetime(x.halfHourEndTime, utc=True).dt.tz_localize(None)
    x = x.drop_duplicates(["bmUnit", "t"])          # month files overlap by one settlement day
    rows = []
    for farm, us in DRYAD.items():
        a = x[x.bmUnit.isin(us)].groupby("t").quantity.sum()
        b = pd.read_csv(C.RAW / "dryad" / f"{farm}.csv", header=None, names=["t", "mwh"],
                        parse_dates=["t"]).set_index("t").mwh
        j = pd.concat([a.rename("ours"), b.rename("dryad")], axis=1, join="inner").dropna()
        d = (j.ours - j.dryad).abs()
        rows.append({"farm": farm, "dryad_rows": len(b), "matched": len(j),
                     "only_dryad": len(b.index.difference(a.index)),
                     "energy_ours_GWh": round(j.ours.sum() / 1e3, 1),
                     "energy_dryad_GWh": round(j.dryad.sum() / 1e3, 1),
                     "corr": round(j.ours.corr(j.dryad), 5),
                     "share_diff_gt_1MWh": round((d > 1).mean(), 4)})
    out = pd.DataFrame(rows)
    out.to_csv(C.RESULTS / "data_dryad_check.csv", index=False)
    return out
