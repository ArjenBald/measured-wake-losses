"""From a relative effect to energy and money.

Hour by hour, the expected energy of the affected farm (pre-event sector x 0.5 m/s curve, scaled by declared
availability, as in the estimate) is multiplied by the estimated relative loss in the hours where the
neighbour is upwind and the wind is 5-11 m/s. Hours with a system-operator instruction are left out: that
energy was not going to be sold. Each lost MWh is valued three ways:
  market  : the hourly market index price (MID, APX day-ahead) - what the electricity was worth
  owner   : the CfD strike for the day (LCCC daily actuals) where the unit is under its CfD, MID before;
            in hours where the contract suspends the difference payment, the market price
  top-up  : strike minus MID where the difference payment applies - what levy-payers no longer pay
owner = market + top-up. MID stands in for the hourly CfD reference price (both GB day-ahead hourly).
Negative-price rules: AR2 contracts (Moray East) get no difference payment in hours inside a run of six or
more negative-price hours; Hornsea 1's 2014 Investment Contracts predate AR1 and are taken to have no such
rule (an assumption; its size is reported).
"""
import numpy as np
import pandas as pd

from . import config as C

END = "2026-11-01"
CONTRACTS = {"hornsea1": dict(cfd="INV-HOR", neg_rule="none"),
             "moray_east": dict(cfd="AR2-MRY", neg_rule="6h", full="2025-04-01")}


def expected_energy(p: pd.DataFrame, farm: str, pre: tuple, start: str, end: str = END) -> pd.DataFrame:
    """Hourly expected energy (MWh) of a farm in every complete, non-instructed hour from `start`."""
    h = p[(p.farm == farm) & (p.n_hh == 2)].dropna(subset=["ws100"]).copy()
    h["cf"] = h.mwh / h.capacity_mw
    full = h.mel_ratio.quantile(0.95)
    h["avail"] = (h.mel_ratio / full).clip(upper=1.0).fillna(1.0)
    h["wsb"] = (h.ws100 * 2).round() / 2
    h["sec"] = ((h.wd100 + 15) // 30 % 12 * 30).astype(int)
    clean = h[(h.instr_hh == 0) & (h.unit_out_hh == 0) & (h.neg_hh == 0) & (h.avail >= 0.5)]
    pre_h = clean[(clean.time >= pre[0]) & (clean.time < pre[1])].assign(cfn=lambda d: d.cf / d.avail)
    by = pre_h.groupby(["sec", "wsb"]).cfn.agg(["mean", "size"])
    overall = pre_h.groupby("wsb").cfn.mean()
    m = by.reindex(pd.MultiIndex.from_frame(h[["sec", "wsb"]]))
    h["exp_mwh"] = np.where(m["size"].values >= 5, m["mean"].values, overall.reindex(h.wsb).values) \
        * h.capacity_mw * h.avail
    h = h[(h.time >= start) & (h.time < end) & (h.instr_hh == 0)].dropna(subset=["exp_mwh"]).copy()
    h["price"] = h.mid_price.fillna(h.mid_price.mean())
    h["date"] = h.time.dt.normalize()
    h["year"] = h.time.dt.year
    return h


def neighbour_dose(p: pd.DataFrame, h: pd.DataFrame, neighbour: str, full: str) -> pd.Series:
    """1 after the neighbour's full output; before it, the neighbour's monthly mean declared availability."""
    w = p[p.farm == neighbour].copy()
    w["month"] = w.time.dt.to_period("M")
    mel = (w.groupby("month").mel_mw.mean() / w.capacity_mw.iloc[0]).clip(0, 1)
    d = pd.Series(1.0, index=h.index)
    early = h.time < full
    d[early] = h.time[early].dt.to_period("M").map(mel).fillna(0).values
    return d


def hourly_loss(p: pd.DataFrame, case: dict, effect: tuple, start: str | None = None, sectors=None) -> pd.DataFrame:
    """Lost MWh per hour for effect = (point, ci_lo, ci_hi) as fractions (negative = loss)."""
    farm = case["farm"]
    h = expected_energy(p, farm, case["pre"], start or case["post"][0])
    h = h[h.sec.isin(sectors or case["upwind"]) & (h.ws100 >= C.WS[0]) & (h.ws100 < C.WS[1])].copy()
    ctr = CONTRACTS.get(farm, {})
    h["dose"] = neighbour_dose(p, h, case["neighbour"], ctr["full"]) if "full" in ctr else 1.0
    for k, lab in enumerate(["pt", "lo", "hi"]):
        h[f"loss_{lab}"] = -effect[k] * h.exp_mwh * h.dose
    return h


def neg_runs(p: pd.DataFrame) -> pd.Series:
    """Hourly flag: the hour belongs to a run of >= 6 consecutive negative-price hours."""
    pr = p.dropna(subset=["mid_price"]).groupby("time").mid_price.first().sort_index()
    pr = pr.reindex(pd.date_range(pr.index.min(), pr.index.max(), freq="h"))
    neg = pr < 0
    run = (neg != neg.shift()).cumsum()
    return (neg.groupby(run).transform("size").where(neg, 0) >= 6).rename("neg6")


def cfd_daily(prefix: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    d = pd.read_csv(C.RAW / "lccc/cfd_actuals_daily.csv", parse_dates=["Settlement_Date"])
    d = d[d.CfD_ID.str.startswith(prefix)].rename(columns={"Settlement_Date": "date"})
    d["date"] = d.date.dt.normalize()
    g = d.groupby("date").apply(lambda x: pd.Series({
        "strike": np.average(x.Strike_Price_GBP_Per_MWh, weights=x.CFD_Generation_MWh.clip(lower=0) + 1e-9),
        "cfd_gen": x.CFD_Generation_MWh.sum()}), include_groups=False)
    share = d.pivot_table(index="date", columns="CfD_ID", values="CFD_Generation_MWh", aggfunc="sum").fillna(0)
    return g, share


def value(p: pd.DataFrame, h: pd.DataFrame, farm: str, hours_per_row: float = 1.0) -> pd.DataFrame:
    """Add market, owner and top-up values (GBP) per hour for each of pt/lo/hi."""
    ctr = CONTRACTS[farm]
    g, _ = cfd_daily(ctr["cfd"])
    h = h.merge(g, left_on="date", right_index=True, how="left")
    h = h.merge(neg_runs(p), left_on="time", right_index=True, how="left")
    h["neg6"] = h.neg6.fillna(False).astype(bool)
    h["under_cfd"] = h.strike.notna()
    h["suspended"] = h.under_cfd & h.neg6 if ctr["neg_rule"] == "6h" else False
    h["paid"] = h.under_cfd & ~h.suspended
    h["owner_price"] = np.where(h.paid, h.strike, h.price)
    for lab in ["pt", "lo", "hi"]:
        L = hours_per_row * h[f"loss_{lab}"]
        h[f"gwh_{lab}"] = L / 1e3
        h[f"market_{lab}"] = L * h.price / 1e6
        h[f"owner_{lab}"] = L * h.owner_price / 1e6
        h[f"topup_{lab}"] = np.where(h.paid, L * (h.strike - h.price), 0.0) / 1e6
    return h


def by_year(h: pd.DataFrame) -> pd.DataFrame:
    cols = [f"{k}_{lab}" for k in ("gwh", "market", "owner", "topup") for lab in ("pt", "lo", "hi")]
    y = h.groupby("year")[cols].sum()
    y["strike"] = h.groupby("year").strike.mean()
    y["months"] = h.groupby("year").time.apply(lambda t: t.dt.to_period("M").nunique())
    y["gwh_in_suspended_hours"] = h[h.suspended].groupby("year").gwh_pt.sum().reindex(y.index).fillna(0)
    return y


def annual_mean(y: pd.DataFrame, years=(2023, 2024, 2025)) -> pd.Series:
    return y.loc[list(years)].mean()
