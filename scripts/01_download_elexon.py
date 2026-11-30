"""Download GB offshore wind data from Elexon (no API key needed).

What it fetches
  1. reference list of all BM units        -> <data_dir>/raw/elexon/bmunits_all.csv
                                              <data_dir>/raw/elexon/bmunits_wind.csv (fuel type WIND)
  2. B1610  actual metered generation per BM unit, half-hourly
                                           -> <data_dir>/raw/elexon/b1610/YYYY-MM.csv
  3. BOALF  bid-offer acceptances (system operator instructions, i.e. constraint curtailment)
                                           -> <data_dir>/raw/elexon/boalf/YYYY-MM.csv
  4. PN     physical notifications (the farm's own planned output)
                                           -> <data_dir>/raw/elexon/pn/YYYY-MM.csv

Run from the project root:
    python scripts/01_download_elexon.py --list-only          # step 1, then look at bmunits_wind.csv
    python scripts/01_download_elexon.py --start 2016-01 --end 2026-10

The download is resumable: months already on disk are skipped.
By default it takes every transmission-connected wind unit (ID starts with "T_").
Use --units T_HOWAO-1 T_HOWBO-1 ... to restrict it.
"""
import argparse
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402

BASE = "https://data.elexon.co.uk/bmrs/api/v1"
OUT = C.RAW / "elexon"
DATASETS = {"b1610": "/datasets/B1610/stream",
            "boalf": "/datasets/BOALF/stream",
            "pn": "/datasets/PN/stream",
            "mels": "/datasets/MELS/stream"}   # Maximum Export Limit: caps declared by the farm (grid limits)
UNITS_PER_CALL = 20      # keep URLs short
PAUSE_S = 0.2


class ApiError(Exception):
    """4xx answer from Elexon: the request itself is wrong, retrying will not help."""


def get_json(path: str, params=None, tries: int = 4):
    for i in range(tries):
        try:
            r = requests.get(BASE + path, params=params, timeout=(10, 120))
        except requests.RequestException as exc:
            print(f"  network retry {i + 1}: {exc}", file=sys.stderr)
            time.sleep(5 * (i + 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(10 * (i + 1))
            continue
        if r.status_code >= 400:
            raise ApiError(f"{r.status_code}: {r.text[:400]}")
        js = r.json()
        return js.get("data", js) if isinstance(js, dict) else js
    raise RuntimeError(f"failed after {tries} tries: {path} {params}")


def list_units() -> pd.DataFrame:
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(get_json("/reference/bmunits/all"))
    df.to_csv(OUT / "bmunits_all.csv", index=False)
    fuel_col = next((c for c in df.columns if c.lower() == "fueltype"), None)
    wind = df[df[fuel_col].astype(str).str.upper() == "WIND"] if fuel_col else df.iloc[0:0]
    wind.to_csv(OUT / "bmunits_wind.csv", index=False)
    print(f"{len(df)} BM units in total, {len(wind)} wind units -> {OUT / 'bmunits_wind.csv'}")
    return wind


def unit_ids(wind: pd.DataFrame) -> list[str]:
    col = next(c for c in ("elexonBmUnit", "bmUnit", "nationalGridBmUnit") if c in wind.columns)
    ids = wind[col].dropna().astype(str)
    return sorted(i for i in ids.unique() if i.startswith("T_"))


def month_range(start: str, end: str):
    for p in pd.period_range(start, end, freq="M"):
        yield p.start_time, (p + 1).start_time, str(p)


# B1610 and PN are filtered by settlement DATE (both ends inclusive),
# BOALF by start TIME. Getting this wrong gives duplicated days or 400s.
DATE_FILTERED = {"b1610", "pn"}
ERRLOG = OUT / "download_errors.log"


def period_params(dataset: str, t0, t1):
    # Elexon reads the "to" date as midnight, i.e. it would return only period 1 of the last day.
    # So we ask up to the first day of the next month and trim to settlementDate afterwards.
    if dataset == "b1610":
        return [("settlementDateFrom", t0.strftime("%Y-%m-%d")), ("settlementDateTo", t1.strftime("%Y-%m-%d"))]
    if dataset in DATE_FILTERED:
        return [("from", t0.strftime("%Y-%m-%d")), ("to", t1.strftime("%Y-%m-%d"))]
    return [("from", t0.strftime("%Y-%m-%dT00:00Z")), ("to", t1.strftime("%Y-%m-%dT00:00Z"))]


def trim_to_month(dataset: str, df: pd.DataFrame, t0, t1) -> pd.DataFrame:
    if dataset not in DATE_FILTERED or "settlementDate" not in df:
        return df    # BOALF: boundary overlaps are removed later when building the panel
    # Keep the first day of the next month too: in summer time its settlement periods 1-2
    # (23:00-00:00 UTC) come back only with THIS month's request. The panel builder
    # drops duplicates on (bmUnit, settlementDate, settlementPeriod).
    sd = pd.to_datetime(df["settlementDate"])
    return df[(sd >= t0) & (sd <= t1)]


def log_error(msg: str) -> None:
    print("  " + msg, file=sys.stderr)
    with open(ERRLOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def fetch_chunk(dataset, chunk, base_params, label):
    """One call for the whole chunk; if Elexon rejects it, fall back to one call per unit
    so a single bad unit ID does not cost the other 19."""
    try:
        return [get_json(DATASETS[dataset], base_params + [("bmUnit", u) for u in chunk])]
    except ApiError as exc:
        if len(chunk) == 1:
            log_error(f"{dataset} {label} {chunk[0]}: {exc}")
            return []
        log_error(f"{dataset} {label} chunk {chunk[0]}..{chunk[-1]} rejected ({exc}); trying unit by unit")
    out = []
    for u in chunk:
        try:
            out.append(get_json(DATASETS[dataset], base_params + [("bmUnit", u)]))
        except ApiError as exc:
            log_error(f"{dataset} {label} {u}: {exc}")
        time.sleep(PAUSE_S)
    return out


def download(dataset: str, units: list[str], start: str, end: str, suffix: str = "") -> None:
    folder = OUT / (dataset + (f"_{suffix}" if suffix else ""))
    folder.mkdir(parents=True, exist_ok=True)
    for t0, t1, label in month_range(start, end):
        target = folder / f"{label}.csv"
        if target.exists():
            continue
        base = period_params(dataset, t0, t1)
        frames = []
        n_chunks = -(-len(units) // UNITS_PER_CALL)
        for k, i in enumerate(range(0, len(units), UNITS_PER_CALL), 1):
            print(f"\r{dataset} {label}: request {k}/{n_chunks} ...", end="", flush=True)
            for data in fetch_chunk(dataset, units[i:i + UNITS_PER_CALL], base, label):
                if data:
                    frames.append(pd.DataFrame(data))
            time.sleep(PAUSE_S)
        print("\r" + " " * 60 + "\r", end="", flush=True)
        if not frames:
            # nothing came back: do not write a file, so the next run tries this month again
            log_error(f"{dataset} {label}: no data, month left for the next run")
            continue
        df = trim_to_month(dataset, pd.concat(frames, ignore_index=True), t0, t1)
        df.to_csv(target, index=False)
        print(f"{dataset} {label}: {len(df):>8} rows")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2016-01")
    ap.add_argument("--end", default="2026-10")
    ap.add_argument("--units", nargs="*", help="BM unit IDs; default: all T_ wind units")
    ap.add_argument("--datasets", nargs="*", default=["b1610", "boalf", "pn"], choices=list(DATASETS))
    ap.add_argument("--list-only", action="store_true")
    ap.add_argument("--suffix", default="", help="write to <dataset>_<suffix>/ (to add units to a finished download)")
    a = ap.parse_args()

    wind = list_units()
    if a.list_only:
        return
    units = a.units or unit_ids(wind)
    print(f"{len(units)} units, {a.start} .. {a.end}, datasets {a.datasets}")
    for ds in a.datasets:
        download(ds, units, a.start, a.end, a.suffix)


if __name__ == "__main__":
    main()
