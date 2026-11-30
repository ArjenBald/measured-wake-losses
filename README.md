# Measured wake losses after a new neighbour

How much energy does an operating offshore wind farm lose when a new farm is built next to it? This
repository measures it from public data for two pairs in Great Britain: **Hornsea 1 after Hornsea 2** (the
main case) and **Moray East after Moray West** (exploratory).

The write-up is in [`paper/paper.md`](paper/paper.md).

## Main result

After Hornsea 2 was built, Hornsea 1's output in the hours with Hornsea 2 upwind fell by **11.1 percentage
points of expected output** (95 % CI −17.4 to −5.1) at 5–11 m/s. This is net of the same change at five
control farms. That is about **63 GWh a year** (CI 29–99), 1.3 % of Hornsea 1's expected output in
2023–2025. It is worth £5.4 m a year at market prices, or about £12 m a year to the owner at its CfD strike
price.

The loss behaves like a wake:

- it sits in the directions where the layout puts Hornsea 2;
- it peaks at 7–9 m/s and vanishes above rated speed;
- it falls mainly on the western sub-array;
- it shrinks when Hornsea 2 is held down for grid reasons.

It holds with a second reanalysis (CERRA) in a test fixed before the data were seen
([`docs/cerra_plan.md`](docs/cerra_plan.md)). On matched terms it equals the Bastankhah wake model and is half
of TurbOPark.

![Monthly sector gap](paper/figures/fig2_monthly_gap.png)

## Method in one paragraph

For each farm, an empirical power curve by 30° direction sector and 0.5 m/s wind-speed bin is fitted before
the neighbour existed. Reanalysis winds contain no wind farms, so this curve gives the expected output in
every later hour without the neighbour's wake. The analysis keeps only hours that carry none of the following:

- a system-operator instruction;
- a reduced declared availability;
- an export-circuit outage;
- a negative price.

In those hours, the change of actual/expected in the sectors facing the neighbour, relative to the other
sectors, is compared before and after the neighbour arrived. The same change at control farms with no new
neighbour is subtracted. Confidence intervals come from a moving-block bootstrap over calendar weeks.

## Data

All inputs are public. The scripts download them; nothing is redistributed here.

| Source | What | Access |
|---|---|---|
| [Elexon BMRS](https://bmrs.elexon.co.uk/) | metered output (B1610), instructions (BOALF), physical notifications (PN), maximum export limits (MELS), market index price (MID) | open, no key |
| [ERA5](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-timeseries) | hourly wind at 10 and 100 m and air/sea temperature at one point per farm | free CDS account and API key |
| [CERRA](https://cds.climate.copernicus.eu/datasets/reanalysis-cerra-height-levels) | 100 m wind every 3 h, 5.5 km grid | free CDS account and API key |
| [LCCC data portal](https://dp.lowcarboncontracts.uk/) | daily CfD generation and strike prices | open |
| Morgan Generation Assets, Annex 4.1, Fig. 1.1 | as-built turbine positions, digitised into `config/hornsea_layout_digitised.csv` | public planning document |
| Nøst (2025), Dryad, doi:10.5061/dryad.w6m905qzk | copy of B1610 used to validate the download | open |

The raw data take about 4.5 GB, almost all of it Elexon data for every GB wind unit. The download takes a
day or more, mostly because of the Copernicus queue for CERRA: requests waited 2–30 hours in late 2026. The
Dryad check is optional. Put the Dryad CSV files in `<data_dir>/raw/dryad/`, or run step 06 with
`--skip-dryad`.

## Reproducing

```
conda env create -f environment.yml
conda activate measured-wake-losses
cp config/local.example.toml config/local.toml   # set data_dir and, for ERA5/CERRA, the CDS key
```

Run the steps in order. Each script says at the top what it reads and writes.

| Step | Script | Output |
|---|---|---|
| Download | `01_download_elexon.py`, `02_download_prices.py`, `03_download_era5.py`, `04_download_cerra.py`, `05_download_lccc.py` | `<data_dir>/raw/` |
| Panel | `06_build_panel.py` | `<data_dir>/interim/panel_hourly.parquet`, `results/data_dryad_check.csv` |
| Main estimate | `10_main_estimate.py` | `results/main_estimate.csv`, event study, gap by year |
| Robustness | `11_robustness.py` | controls, availability, curve validation, filters, synthetic control |
| Units and neighbour state | `12_units_and_neighbour.py` | per-unit estimates, matched outage hours, event tests |
| Geometry | `13_geometry.py` | sector variants, directional change, exposure index |
| Wake models | `14_wake_models.py` | PyWake benchmark (TurbOPark, Bastankhah) |
| CERRA | `15_cerra.py` | ERA5 vs CERRA checks |
| Energy and money | `16_valuation.py` | GWh, market value, CfD revenue |
| Moray | `17_moray.py` | Moray East tests and dose-response |
| Figures | `20_figures.py` | `paper/figures/` |
| Check | `99_check_results.py` | compares a fresh run with the numbers in the paper |

Bootstrap seeds are fixed, so a fresh run reproduces the tables in `results/` exactly. `tools/` holds two
helpers for the Copernicus queue: `cds_queue.py` lists or cancels your requests, and `cds_availability.py`
shows which months the CDS holds.

## Repository layout

| Path | Content |
|---|---|
| `src/wakeloss/` | the analysis package: panel, expected output, estimators, valuation, geometry, wake models |
| `scripts/` | numbered steps |
| `config/` | farm list, digitised turbine layout, local settings |
| `results/` | result tables used by the paper |
| `paper/` | the write-up and its figures |
| `docs/` | the analysis plan for the CERRA re-estimate |
| `tools/` | Copernicus queue helpers |

## Limitations

This is an observational estimate for one treated farm and one event. It rests on reanalysis winds, not
measured ones, and on hours the system operator did not curtail. The Moray case is exploratory. See
Section 8 of the paper.

## Licence and attribution

- Code: MIT ([`LICENSE`](LICENSE)).
- Paper, figures and result tables: CC BY 4.0 ([`LICENSE-text`](LICENSE-text)).
- Elexon data: BMRS open data licence.
- ERA5 and CERRA: generated using Copernicus Climate Change Service information; neither the European
  Commission nor ECMWF is responsible for any use of it.
- LCCC data: Open Government Licence v3.0.

To cite this work, see [`CITATION.cff`](CITATION.cff).

Analysis and code developed with AI assistance.
