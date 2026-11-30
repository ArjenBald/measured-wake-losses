"""Energy and money: the estimated relative losses turned into GWh and GBP (src/wakeloss/valuation.py).

    python scripts/16_valuation.py
      -> results/valuation_by_year.csv     Hornsea 1 and Moray East by year: GWh, market value, owner revenue,
                                           CfD top-up, energy in negative-price and suspended hours
         results/valuation_summary.csv     Hornsea 1, 2023-2025 mean, for the main estimate and alternatives
                                           (other control sets, DiD, each 3-hourly phase, ERA5 vs CERRA)

Effects are read from the estimate files (run steps 10, 11, 15 and 17 first). The CERRA and 3-hourly rows
use only every third hour, each standing for three hours, with the effect estimated on those hours.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import cerra, config as C, valuation as V  # noqa: E402

H, M = C.HORNSEA, C.MORAY
R = C.RESULTS


def effect(file: str, col: str, label: str, value_col: str = "estimate_pp") -> tuple:
    d = pd.read_csv(R / file)
    r = d[d[col] == label].iloc[0]
    return r[value_col] / 100, r.ci95_lo / 100, r.ci95_hi / 100


def summarise(p, h, label, eff, hours_per_row=1.0, total_expected=None) -> dict:
    y = V.annual_mean(V.by_year(V.value(p, h, H["farm"], hours_per_row)))
    out = {"estimate": label, "effect_pp": round(100 * eff[0], 1),
           "GWh": round(y.gwh_pt, 1), "GWh_lo": round(y.gwh_hi, 1), "GWh_hi": round(y.gwh_lo, 1),
           "GBPm_market": round(y.market_pt, 2), "GBPm_market_lo": round(y.market_hi, 2),
           "GBPm_market_hi": round(y.market_lo, 2), "GBPm_owner": round(y.owner_pt, 2),
           "GBPm_owner_lo": round(y.owner_hi, 2), "GBPm_owner_hi": round(y.owner_lo, 2),
           "GBPm_topup": round(y.topup_pt, 2)}
    if total_expected:
        out["pct_of_expected_output"] = round(100 * y.gwh_pt / total_expected, 2)
    return out


def main() -> None:
    p = pd.read_parquet(C.PANEL)

    # 1. by year, both farms, main effects (lo/hi columns: smaller and larger loss)
    rows = []
    cases = [(H, effect("main_estimate.csv", "specification", "Main: triple difference, five controls")),
             (M, effect("moray_tests.csv", "test", "Moray East: Moray West upwind 210-270 vs other", "change_pp"))]
    for case, eff in cases:
        start = case["ramp"][0] if case is M else case["post"][0]      # Moray: commissioning ramp scaled by dose
        h = V.value(p, V.hourly_loss(p, case, eff, start=start), case["farm"])
        y = V.by_year(h)
        for yr, r in y.iterrows():
            rows.append({"farm": case["farm"], "year": yr, "months": int(r.months), "effect_pp": round(100 * eff[0], 1),
                         "strike_GBP_MWh": round(r.strike, 1),
                         "MID_loss_weighted": round(r.market_pt / r.gwh_pt * 1e3, 1),
                         "GWh": round(r.gwh_pt, 1), "GWh_lo": round(r.gwh_hi, 1), "GWh_hi": round(r.gwh_lo, 1),
                         "GBPm_market": round(r.market_pt, 2), "GBPm_owner": round(r.owner_pt, 2),
                         "GBPm_owner_lo": round(r.owner_hi, 2), "GBPm_owner_hi": round(r.owner_lo, 2),
                         "GBPm_topup": round(r.topup_pt, 2),
                         "GWh_in_negative_price_hours": round(h[(h.year == yr) & (h.price < 0)].gwh_pt.sum(), 2),
                         "GWh_in_suspended_hours": round(r.gwh_in_suspended_hours, 2)})
    by = pd.DataFrame(rows)
    by.to_csv(R / "valuation_by_year.csv", index=False)
    print(by.to_string(index=False))

    # 2. Hornsea 1 summary, 2023-2025 mean, main and alternatives
    total = V.expected_energy(p, H["farm"], H["pre"], *C.VALUATION_YEARS).exp_mwh.sum() / 3 / 1e3
    summ = []
    for spec, label in [("Main: triple difference, five controls", "main: triple difference, five controls"),
                        ("Triple difference, Irish Sea controls", "Irish Sea controls"),
                        ("Triple difference, North Sea controls", "North Sea controls"),
                        ("Hornsea 1 alone (DiD)", "Hornsea 1 alone (DiD)")]:
        eff = effect("main_estimate.csv", "specification", spec)
        summ.append(summarise(p, V.hourly_loss(p, H, eff), label, eff, total_expected=total))
    for k, spec in enumerate(["hours 0, 3, 6, ...", "hours 1, 4, 7, ...", "hours 2, 5, 8, ..."]):
        eff = effect("hour_subsamples.csv", "specification", spec)
        q = p[p.time.dt.hour % 3 == k]
        summ.append(summarise(q, V.hourly_loss(q, H, eff), f"3-hourly phase: {spec}", eff, 3.0, total))
    c = cerra.load()
    for wind in ["ERA5", "CERRA"]:
        d = pd.read_csv(R / "cerra_main.csv").query("wind == @wind and controls == 'all five'").iloc[0]
        eff = (d.estimate_pp / 100, d.ci95_lo / 100, d.ci95_hi / 100)
        q = cerra.on_cerra_hours(p, c, wind)
        summ.append(summarise(q, V.hourly_loss(q, H, eff), f"CERRA hours, {wind} winds", eff, 3.0, total))
    s = pd.DataFrame(summ)
    s.to_csv(R / "valuation_summary.csv", index=False)
    print(f"\nHornsea 1 expected output 2023-2025 (non-instructed hours, availability-scaled): {total:.0f} GWh/yr")
    print(s.to_string(index=False))


if __name__ == "__main__":
    main()
