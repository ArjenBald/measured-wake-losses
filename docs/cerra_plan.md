# Main estimate with CERRA winds: analysis plan and result

The plan below was written on 2026-11-25, before any CERRA data after 2021-11 had been downloaded, and committed
in the project's earlier working repository. It is reproduced unchanged except that script and file names now
point to this repository. The result follows the plan.

## Why
CERRA showed that ERA5's 100 m wind speed at Hornsea 1 shifts between direction sectors from one year to the
next (2020 to 2021: about 3.6 % between 240-300 degrees and the other sectors, about 9 pp of expected output).
The main estimate (about -11 pp) assumes that ERA5's error is the same before and after Hornsea 2. This plan
tests that.

## Data
CERRA 100 m wind speed and direction (reanalysis-cerra-height-levels, analyses every 3 h), nearest grid point to
each farm, from 2022-08 to the last month the CDS holds (at most 2025-12). 2020-2021 were already downloaded.

## Primary specification (unchanged except for the wind input and the 3-hourly sampling)
- Hornsea 1, sectors 240-300 degrees vs the other sectors; clean hours; 5-11 m/s; MEL availability.
- Pre 2020-01 to 2021-11; post 2022-08 to the last full CERRA month (at most 2025-12).
- Triple difference against all five controls; moving-block bootstrap over calendar weeks.
- Computed twice on exactly the same 3-hourly hours: with ERA5 winds and with CERRA winds. The hourly ERA5
  estimate is not the comparison, because the samples differ.

## Decision rule
- Robust: both estimates negative and both 95 % CIs exclude 0. Both are reported; the headline keeps the
  hourly ERA5 number and states the CERRA value next to it.
- Same sign, CERRA CI includes 0: the loss is consistent across reanalyses in sign, its size is uncertain; the
  stated range is widened to cover both.
- CERRA estimate >= 0: the main result is not robust to the choice of reanalysis; the headline is withdrawn to
  "not established".
- If the two point estimates differ by more than half of the ERA5 estimate, that is flagged whatever the case.

## Secondary (reported, not used for the decision)
DiD on Hornsea 1 alone; triple difference against Irish Sea and North Sea controls separately; gap by year;
"ERA5 speed + CERRA direction" and "CERRA speed + ERA5 direction"; curve validation (fit 2020, test 2021 and
the reverse) with CERRA and ERA5 on the same hours.

## Addendum (2026-11-28, before these runs): per unit and Moray East
Same approach and decision rule for (a) the western Hornsea 1 unit (T_HOWAO-1), with the west-minus-east
gradient as a second quantity and the centre and east units reported without a decision; and (b) Moray East's
pre/post test and MEL-dose slope, run once CERRA covers the Moray windows.

## Result
`python scripts/15_cerra.py` -> `results/cerra_main.csv`, `results/cerra_units.csv`, `results/cerra_moray.csv`.
CERRA covers 2020-01 to 2026-08. Hornsea 1: pre 100 weeks, post 169 weeks (2022-08 to 2025-12).

- Main estimate, all five controls: ERA5 -13.4 pp, CERRA -14.8 pp on the same hours; both CIs exclude 0 and the
  two differ by 1.4 pp. **Robust.** Every secondary variant (DiD, Irish Sea, North Sea, the two mixed inputs)
  agrees in sign and size. The 3-hourly ERA5 estimate (-13.4) is larger than the hourly one (-11.1); that is
  the sampling of hours, which is why the comparison is made on identical hours.
- Western unit: ERA5 -17.0, CERRA -17.8. **Robust.** The west-minus-east gradient is -11.9 pp with either input.
- Moray East pre/post: ERA5 -18.2, CERRA -24.2 (post to 2026-08). **Robust**, and the larger loss with CERRA
  means the size of Moray East's loss is not an ERA5 artefact. The MEL-dose slope has the same sign with both
  inputs; its ERA5 interval on the 3-hourly sample includes 0, so its size is uncertain.
- The 2020-to-2021 jump of Hornsea 1's gap seen with ERA5 (+8.9 pp) disappears with CERRA speed (-2.0 to -3.0
  pp): it was an ERA5 wind-speed artefact inside the pre window, and the main estimate is unchanged by it.
