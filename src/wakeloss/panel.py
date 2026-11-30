"""Hourly panel: one row per farm and hour with metered output, operating flags, prices and ERA5 weather.

Built by scripts/06_build_panel.py -> <data_dir>/interim/panel_hourly.parquet

One row per farm and hour (UTC, ERA5 time stamp). An ERA5 value at hh:00 is instantaneous, so the hour
block is hh-0:30 .. hh+0:30, i.e. the two half-hours that END at hh:00 and hh:30.

Columns
  mwh            metered output in the hour block (B1610, sum over the farm's BM units)
  n_hh           half-hours present (2 = complete)
  instr_hh       half-hours with any system operator instruction (BOALF) on any of the farm's units
  pn_mwh         energy the farm itself planned (PN)
  curt_mwh       rough curtailment estimate: PN minus metered in instructed half-hours, floored at 0
  unit_out_hh    half-hours where one BM unit (one export circuit) is at ~0 while its sibling units produce
                 (unit CF < 0.02, median sibling CF > 0.3, no SO instruction): grid/export outage, drop these
  mid_price      mean APX market index price of the two half-hours (GBP/MWh); NaN where Elexon has none
  neg_hh         half-hours with MID price < 0 (CfD farms are not paid then and self-curtail; not in BOALF)
  mel_ratio      lowest declared Maximum Export Limit of the hour, summed over the farm's units, divided by
                 their registered capacity (MELS; latest notification per period). Used as declared
                 availability: caps from grid limits or intertrips are invisible in BOALF
  avail_mwh      mwh + curt_mwh (energy the farm could have delivered; instructed hours are excluded later)
  ws100, wd100   ERA5 wind speed (m/s) and direction the wind blows FROM (deg) at 100 m
  shear          ln(ws100/ws10)/ln(10): wind-shear exponent, a stability proxy (high = stable)
  dT_air_sea     t2m - sst (K): > 0 stable, < 0 unstable
  rho            air density at the surface (kg/m3)
  blh            boundary layer height (m)
Known limits: PN contains the farm's own forecast error; self-curtailment at negative prices is not in
BOALF, which is why negative-price hours are flagged from the market index price.
"""
import io
import zipfile
import numpy as np
import pandas as pd

from . import config as C

RAW = C.RAW
OUT = C.PANEL
FARMS = C.FARMS
UNIT2FARM = {u: r.farm for r in FARMS.itertuples() for u in r.bm_units.split(";")}
UNITS = list(UNIT2FARM)


def read_months(dataset: str, cols: list[str]) -> pd.DataFrame:
    """All month files of a dataset, including add-on folders <dataset>_<suffix>/ (extra units)."""
    parts = []
    files = sorted((RAW / "elexon" / dataset).glob("*.csv"))
    for extra in sorted((RAW / "elexon").glob(f"{dataset}_*")):
        files += sorted(extra.glob("*.csv"))
    for f in files:
        x = pd.read_csv(f, usecols=cols)
        parts.append(x[x.bmUnit.isin(UNITS)])
    return pd.concat(parts, ignore_index=True)


def half_hour_key(df: pd.DataFrame) -> pd.Series:
    """End time (UTC) of the settlement period from settlementDate (UK local day) + period number."""
    day = pd.to_datetime(df.settlementDate).dt.tz_localize("Europe/London").dt.tz_convert("UTC")
    # settlement day starts at local midnight; add 30 min per period. tz_localize handles the clock-change days.
    return (day + pd.to_timedelta(df.settlementPeriod * 30, unit="min")).dt.tz_localize(None)


def metered() -> pd.DataFrame:
    x = read_months("b1610", ["bmUnit", "settlementDate", "settlementPeriod", "halfHourEndTime", "quantity"])
    x = x.drop_duplicates(["bmUnit", "settlementDate", "settlementPeriod"])
    x["t_end"] = pd.to_datetime(x.halfHourEndTime, utc=True).dt.tz_localize(None)
    return x[["bmUnit", "t_end", "quantity"]]


def planned() -> pd.DataFrame:
    x = read_months("pn", ["bmUnit", "settlementDate", "settlementPeriod", "timeFrom", "timeTo", "levelFrom", "levelTo"])
    x = x.drop_duplicates()
    t0 = pd.to_datetime(x.timeFrom, utc=True)
    t1 = pd.to_datetime(x.timeTo, utc=True)
    x["mwh"] = (x.levelFrom + x.levelTo) / 2 * (t1 - t0).dt.total_seconds() / 3600
    x["t_end"] = half_hour_key(x)
    return x.groupby(["bmUnit", "t_end"], as_index=False).mwh.sum().rename(columns={"mwh": "pn"})


def instructed() -> pd.DataFrame:
    """Half-hours (by end time) overlapped by any BOALF instruction segment."""
    x = read_months("boalf", ["bmUnit", "timeFrom", "timeTo", "acceptanceNumber"])
    x = x.drop_duplicates(["bmUnit", "acceptanceNumber", "timeFrom"])
    t0 = pd.to_datetime(x.timeFrom, utc=True).dt.tz_localize(None)
    t1 = pd.to_datetime(x.timeTo, utc=True).dt.tz_localize(None)
    first = t0.dt.floor("30min") + pd.Timedelta("30min")       # end of the half-hour containing t0
    last = (t1 - pd.Timedelta("1s")).dt.floor("30min") + pd.Timedelta("30min")
    n = ((last - first) / pd.Timedelta("30min")).astype(int) + 1
    rep = x.loc[x.index.repeat(n), ["bmUnit"]].copy()
    rep["t_end"] = np.repeat(first.values, n) + pd.to_timedelta(
        np.concatenate([np.arange(k) for k in n]) * 30, unit="min")
    rep["instr"] = 1
    return rep.drop_duplicates()


def unit_outages(hh: pd.DataFrame) -> pd.DataFrame:
    """Flag (farm, t_end) where a whole BM unit is down while its siblings run (export circuit outage)."""
    caps = pd.read_csv(RAW / "elexon/bmunits_wind.csv").drop_duplicates("elexonBmUnit") \
        .set_index("elexonBmUnit").generationCapacity
    x = hh[hh.instr == 0].copy()
    x["cf"] = x.quantity * 2 / x.bmUnit.map(caps)
    flags = []
    for farm, g in x.groupby("farm"):
        w = g.pivot_table(index="t_end", columns="bmUnit", values="cf")
        if w.shape[1] < 2:
            continue
        sib = pd.DataFrame({u: w.drop(columns=u).median(axis=1) for u in w.columns})
        out = ((w < 0.02) & (sib > 0.3)).any(axis=1)
        flags.append(pd.DataFrame({"farm": farm, "t_end": out.index, "unit_out": out.values.astype(int)}))
    return pd.concat(flags, ignore_index=True)


def prices() -> pd.DataFrame:
    m = pd.concat(pd.read_csv(f) for f in sorted((RAW / "prices/mid").glob("*.csv")))
    m = m[m.dataProvider == "APXMIDP"].drop_duplicates(["settlementDate", "settlementPeriod"])
    m["t_end"] = half_hour_key(m)
    m["neg"] = (m.price < 0).astype(int)
    return m[["t_end", "price", "neg"]]


def mels() -> pd.DataFrame:
    f = sorted((RAW / "elexon/mels").glob("*.csv"))
    if not f:
        return pd.DataFrame(columns=["farm", "t_end", "mel"])
    x = read_months("mels", ["bmUnit", "settlementDate", "settlementPeriod", "levelFrom", "levelTo",
                             "notificationTime", "notificationSequence"])
    x["t_end"] = half_hour_key(x)
    x = x.sort_values(["notificationTime", "notificationSequence"])
    last = x.groupby(["bmUnit", "t_end"]).notificationTime.transform("max")
    x = x[x.notificationTime == last]
    x["lvl"] = x[["levelFrom", "levelTo"]].min(axis=1)
    u = x.groupby(["bmUnit", "t_end"], as_index=False).lvl.min()
    u["farm"] = u.bmUnit.map(UNIT2FARM)
    return u.groupby(["farm", "t_end"], as_index=False).lvl.sum().rename(columns={"lvl": "mel"})


def era5() -> pd.DataFrame:
    parts = []
    for f in sorted((RAW / "era5/points").glob("*.zip")):
        z = zipfile.ZipFile(f)
        d = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), parse_dates=["valid_time"])
        d["era5_point"] = f.stem
        parts.append(d)
    d = pd.concat(parts, ignore_index=True).rename(columns={"valid_time": "time"})
    d["ws100"] = np.hypot(d.u100, d.v100)
    d["ws10"] = np.hypot(d.u10, d.v10)
    d["wd100"] = (np.degrees(np.arctan2(-d.u100, -d.v100)) % 360).round(1)
    d["shear"] = np.log(d.ws100 / d.ws10.clip(lower=0.1)) / np.log(10)
    d["dT_air_sea"] = d.t2m - d.sst
    d["rho"] = d.sp / (287.05 * d.t2m)
    return d[["era5_point", "time", "ws100", "wd100", "shear", "dT_air_sea", "rho", "blh"]]


def build() -> pd.DataFrame:
    m = metered()
    print(f"B1610: {len(m):,} unit half-hours")
    p = planned()
    print(f"PN:    {len(p):,} unit half-hours")
    b = instructed()
    print(f"BOALF: {len(b):,} instructed unit half-hours")

    hh = m.merge(p, on=["bmUnit", "t_end"], how="left").merge(b, on=["bmUnit", "t_end"], how="left")
    hh["instr"] = hh.instr.fillna(0).astype(int)
    hh["curt"] = np.where(hh.instr == 1, (hh.pn - hh.quantity).clip(lower=0), 0.0)
    hh["farm"] = hh.bmUnit.map(UNIT2FARM)
    hh["time"] = (hh.t_end - pd.Timedelta("15min")).dt.round("h")

    # farm-level half-hours first (n_hh counts half-hours, not unit rows)
    fh = hh.groupby(["farm", "t_end", "time"], as_index=False).agg(
        mwh=("quantity", "sum"), pn_mwh=("pn", "sum"), curt_mwh=("curt", "sum"), instr=("instr", "max"))
    fh = fh.merge(unit_outages(hh), on=["farm", "t_end"], how="left")
    fh["unit_out"] = fh.unit_out.fillna(0).astype(int)
    fh = fh.merge(prices(), on="t_end", how="left")
    fh = fh.merge(mels(), on=["farm", "t_end"], how="left")
    panel = fh.groupby(["farm", "time"], as_index=False).agg(
        mwh=("mwh", "sum"), pn_mwh=("pn_mwh", "sum"), curt_mwh=("curt_mwh", "sum"),
        n_hh=("t_end", "size"), instr_hh=("instr", "sum"), unit_out_hh=("unit_out", "sum"),
        mid_price=("price", "mean"), neg_hh=("neg", "sum"), mel_mw=("mel", "min"))
    panel["avail_mwh"] = panel.mwh + panel.curt_mwh

    cap = FARMS.set_index("farm")
    panel["capacity_mw"] = panel.farm.map(cap.capacity_mw)
    panel["era5_point"] = panel.farm.map(cap.era5_point)
    panel["mel_ratio"] = panel.mel_mw / panel.capacity_mw
    panel = panel.merge(era5(), on=["era5_point", "time"], how="left")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"{OUT}: {len(panel):,} rows")
    s = panel.groupby("farm").agg(first=("time", "min"), last=("time", "max"), hours=("time", "size"),
                                  complete=("n_hh", lambda v: (v == 2).mean()),
                                  instr_share=("instr_hh", lambda v: (v > 0).mean()),
                                  unit_out_share=("unit_out_hh", lambda v: (v > 0).mean()),
                                  neg_share=("neg_hh", lambda v: (v > 0).mean()),
                                  mel_capped=("mel_ratio", lambda v: (v < 0.95).mean()),
                                  cf=("mwh", "sum"), curt_GWh=("curt_mwh", "sum"), era5_nan=("ws100", lambda v: v.isna().mean()))
    s["cf"] = s.cf / (s.hours * cap.capacity_mw.reindex(s.index))
    s["curt_GWh"] /= 1e3
    num = s.select_dtypes("number").columns
    s[num] = s[num].round(3)
    print(s.to_string())
    return panel
