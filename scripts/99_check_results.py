"""Check that a fresh run reproduces the numbers quoted in paper/paper.md.

    python scripts/99_check_results.py   (after steps 06-17)

Each check reads one value from results/ and compares it with the value in the paper. Bootstrap seeds are
fixed, so point estimates and intervals should match to rounding; the tolerance allows for last-digit
rounding only. A failure means the data or the code changed - update the paper, not the tolerance.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402

R = C.RESULTS

# (description, file, row filter as {column: value}, column, value quoted in the paper, tolerance)
CHECKS = [
    ("B1610 matches the Dryad copy, Hornsea 1 GWh", "data_dryad_check.csv", {"farm": "HornseaOne"}, "energy_ours_GWh", 23217.4, 0.5),
    ("main triple difference, pp", "main_estimate.csv", {"specification": "Main: triple difference, five controls"}, "estimate_pp", -11.1, 0.05),
    ("main triple difference, CI low", "main_estimate.csv", {"specification": "Main: triple difference, five controls"}, "ci95_lo", -17.4, 0.05),
    ("main triple difference, CI high", "main_estimate.csv", {"specification": "Main: triple difference, five controls"}, "ci95_hi", -5.1, 0.05),
    ("Hornsea 1 alone (DiD), pp", "main_estimate.csv", {"specification": "Hornsea 1 alone (DiD)"}, "estimate_pp", -10.3, 0.05),
    ("Irish Sea controls, pp", "main_estimate.csv", {"specification": "Triple difference, Irish Sea controls"}, "estimate_pp", -13.2, 0.05),
    ("North Sea controls, pp", "main_estimate.csv", {"specification": "Triple difference, North Sea controls"}, "estimate_pp", -10.1, 0.05),
    ("placebo date 2021 vs 2020, pp", "main_estimate.csv", {"specification": "Placebo date: 2021 vs 2020, five controls"}, "estimate_pp", 4.3, 0.05),
    ("synthetic control, pp", "synthetic_control.csv", {"treated": "hornsea1"}, "effect_pp", -10.4, 0.05),
    ("energy lost, GWh/yr 2023-25", "valuation_summary.csv", {"estimate": "main: triple difference, five controls"}, "GWh", 63.0, 0.05),
    ("energy lost, % of expected output", "valuation_summary.csv", {"estimate": "main: triple difference, five controls"}, "pct_of_expected_output", 1.30, 0.005),
    ("market value, GBP m/yr", "valuation_summary.csv", {"estimate": "main: triple difference, five controls"}, "GBPm_market", 5.40, 0.005),
    ("owner revenue under CfD, GBP m/yr", "valuation_summary.csv", {"estimate": "main: triple difference, five controls"}, "GBPm_owner", 12.07, 0.005),
    ("west unit, pp (five controls)", "units_vs_farm.csv", {"series": "T_HOWAO-1", "controls": "five controls"}, "change_pp", -17.0, 0.05),
    ("farm as sum of units, GWh", "units_vs_farm.csv", {"series": "farm (sum of units)", "controls": "five controls"}, "loss_GWh", 54.9, 0.05),
    ("Hornsea 2 circuit out vs matched normal", "h2_outage_matched.csv", {"state": "H2 one export circuit down"}, "difference", 0.169, 0.0005),
    ("Hornsea 2 instructed down vs matched normal", "h2_outage_matched.csv", {"state": "H2 instructed down by SO"}, "difference", 0.186, 0.0005),
    ("deficit events, exposed minus unexposed, pp", "h2_events_deficit.csv", {"group": "exposed minus unexposed"}, "h1_change_pp", 33.6, 0.05),
    ("continuous exposure slope, GWh/yr", "exposure_continuous.csv", {"rotation_deg": 0, "controls": "five"}, "loss_GWh_per_yr", 79.2, 0.05),
    ("Bastankhah like-for-like, GWh/yr", "wakemodel_like_for_like.csv", {"model": "bastankhah", "speeds": "5-11 m/s"}, "on_empirical_baseline_GWh", 63.8, 0.05),
    ("TurbOPark like-for-like, GWh/yr", "wakemodel_like_for_like.csv", {"model": "turbopark", "speeds": "5-11 m/s"}, "on_empirical_baseline_GWh", 136.9, 0.05),
    ("CERRA hours, ERA5 winds, pp", "cerra_main.csv", {"wind": "ERA5", "controls": "all five"}, "estimate_pp", -13.4, 0.05),
    ("CERRA hours, CERRA winds, pp", "cerra_main.csv", {"wind": "CERRA", "controls": "all five"}, "estimate_pp", -14.8, 0.05),
    ("Moray East pre/post, pp", "moray_tests.csv", {"test": "Moray East: Moray West upwind 210-270 vs other"}, "change_pp", -19.5, 0.05),
    ("Moray East MEL-dose slope, pp", "moray_dose.csv", {"version": "Moray West period, dose = declared availability (MEL)"}, "effect_pp_per_full_MW", -16.4, 0.05),
]


def main() -> int:
    fails = 0
    for desc, file, where, col, quoted, tol in CHECKS:
        try:
            d = pd.read_csv(R / file)
            for k, v in where.items():
                d = d[d[k] == v]
            got = float(d[col].iloc[0])
            ok = abs(got - quoted) <= tol + 1e-9
        except (FileNotFoundError, IndexError, KeyError) as e:
            got, ok = f"missing ({type(e).__name__})", False
        fails += not ok
        print(f"{'ok  ' if ok else 'FAIL'}  {desc:48s} paper {quoted:>9}  run {got}")
    print(f"\n{len(CHECKS) - fails} of {len(CHECKS)} checks passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
