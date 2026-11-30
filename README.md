# Measured wake losses after a new neighbour

How much energy does an operating offshore wind farm lose when a new farm is built next to it?
This repository measures it from public data for two pairs in Great Britain: **Hornsea 1 after Hornsea 2**
(main case) and **Moray East after Moray West** (exploratory).

> Work in progress: results, figures and the paper are being added.

## Repository layout

| Path | Content |
|---|---|
| `src/wakeloss/` | the analysis package |
| `scripts/` | numbered steps, run in order |
| `config/` | farm list, digitised turbine layout, local settings |
| `results/` | result tables used by the paper |
| `paper/` | the write-up and its figures |
| `tools/` | helpers for the Copernicus download queue |

## Reproducing

```
conda env create -f environment.yml
conda activate measured-wake-losses
cp config/local.example.toml config/local.toml   # set data_dir and the CDS key
```

## Licence

Code: MIT (`LICENSE`). Paper, figures and result tables: CC BY 4.0 (`LICENSE-text`).

Analysis and code developed with AI assistance.
