"""CERRA (Copernicus European Regional ReAnalysis, 5.5 km, 3-hourly analyses) 100 m wind at the farm points,
as an independent check on ERA5 winds. scripts/04_download_cerra.py writes data/raw/cerra/points_*.csv."""
import sys

import pandas as pd

from . import config as C

WINDS = {"ERA5": ("ws100", "wd100"), "CERRA": ("ws_c", "wd_c"),
         "ERA5 speed, CERRA dir": ("ws100", "wd_c"), "CERRA speed, ERA5 dir": ("ws_c", "wd100")}


def load() -> pd.DataFrame:
    files = sorted((C.RAW / "cerra").glob("points_*.csv"))
    if not files:
        sys.exit("no CERRA files in data/raw/cerra - run scripts/04_download_cerra.py first")
    parts = [pd.read_csv(f, parse_dates=["time"]).assign(var=f.stem.split("_", 1)[1].rsplit("_", 1)[0]) for f in files]
    c = pd.concat(parts).pivot_table(index=["farm", "time"], columns="var", values="value").reset_index()
    return c.rename(columns={"wind_speed": "ws_c", "wind_direction": "wd_c"}).dropna(subset=["ws_c", "wd_c"])


def on_cerra_hours(p: pd.DataFrame, c: pd.DataFrame, wind: str = "ERA5") -> pd.DataFrame:
    """Panel cut to the CERRA analysis hours, with speed and direction taken from the named wind input."""
    q = p.merge(c, on=["farm", "time"], how="inner")
    ws, wd = WINDS[wind]
    q["ws100"], q["wd100"] = q[ws], q[wd]
    return q


def circ_diff(a, b):
    return (a - b + 180) % 360 - 180
