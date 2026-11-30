"""Paths, study design and constants. Everything a script needs to agree on lives here."""
import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
_LOCAL = ROOT / "config" / "local.toml"


def _read_settings(path: Path) -> dict:
    """Flat key = "value" settings file (a TOML subset, so no extra dependency)."""
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


_SETTINGS = _read_settings(_LOCAL)

DATA = (ROOT / _SETTINGS.get("data_dir", "data")).resolve()
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PANEL = INTERIM / "panel_hourly.parquet"
RESULTS = ROOT / "results"
FIGURES = ROOT / "paper" / "figures"
for _d in (RESULTS, FIGURES):
    _d.mkdir(parents=True, exist_ok=True)

FARMS = pd.read_csv(ROOT / "config" / "farms.csv")
LAYOUT = ROOT / "config" / "hornsea_layout_digitised.csv"


def cdsapi_key() -> str:
    key = os.environ.get("CDSAPI_KEY") or _SETTINGS.get("cdsapi_key", "")
    if not key:
        raise SystemExit("No CDS key: set cdsapi_key in config/local.toml or the CDSAPI_KEY environment variable")
    return key


CDSAPI_URL = os.environ.get("CDSAPI_URL", "https://cds.climate.copernicus.eu/api")

# ---------------------------------------------------------------- study design
WS = (5, 11)                     # m/s band where a wake costs energy and the data resolve it
N_BOOT = 1000
CONTROLS = ["walney12", "walney_ext", "wods", "westermost_rough", "humber_gateway"]
CONTROL_SETS = {"all five": CONTROLS,
                "Irish Sea": ["walney12", "walney_ext", "wods"],
                "North Sea": ["westermost_rough", "humber_gateway"]}

HORNSEA = dict(farm="hornsea1", neighbour="hornsea2",
               pre=("2020-01-01", "2021-12-01"),      # before Hornsea 2
               ramp=("2021-12-01", "2022-08-01"),     # Hornsea 2 commissioning, excluded
               post=("2022-08-01", "2026-01-01"),     # Hornsea 2 at full output
               upwind=[240, 270, 300])                # 30-deg sectors around the farm-centre bearing (296 deg)

MORAY = dict(farm="moray_east", neighbour="moray_west",
             pre=("2021-08-01", "2024-05-01"),
             ramp=("2024-05-01", "2025-04-01"),
             post=("2025-04-01", "2026-11-01"),
             upwind=[210, 240, 270])                  # Moray West at 239 deg, 20 km

VALUATION_YEARS = ("2023-01-01", "2026-01-01")        # full post-event years used for GWh and money
