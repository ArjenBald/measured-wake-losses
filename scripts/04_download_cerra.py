"""CERRA 100 m wind at the farm points, an independent check on ERA5 (CDS key from config/local.toml or CDSAPI_KEY).

    python scripts/04_download_cerra.py      # default 2020-01 .. 2026-08 (the study uses 2020-21 and 2022-08 on)
    python scripts/04_download_cerra.py --start 2022-01 --end 2023-12 --months 3 --workers 2

CERRA (Copernicus European Regional ReAnalysis, SMHI; HARMONIE-ALADIN, 5.5 km, own 3D-Var data assimilation)
has its own model and data assimilation (driven by ERA5 at its lateral boundaries), a 5x finer grid than
ERA5 and 100 m height-level output.
Dataset: reanalysis-cerra-height-levels, analyses every 3 h (00, 03, .., 21 UTC).
The CDS API cannot cut a sub-area from CERRA, so every request returns the whole European domain
(~2-3 MB per field). The script therefore works in blocks of months: download the GRIB, read it one field
at a time, take the nearest grid point to each farm, write a small CSV per variable and month, delete the
GRIB. Re-running skips months already done and first extracts any GRIB left by an interrupted run.
The CDS queue, not the transfer, sets the pace (in late 2026 a CERRA request waited 2-10 h and ran for
~30 s), so each request carries both variables and several months (--months, default 3); a request the
CDS rejects as too large is split into single months.

Writes: <data_dir>/raw/cerra/points_<variable>_<YYYY-MM>.csv  (time, farm, value)
"""
import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402

OUT = C.RAW / "cerra"
DATASET = "reanalysis-cerra-height-levels"
VARS = ["wind_speed", "wind_direction"]
TIMES = [f"{h:02d}:00" for h in range(0, 24, 3)]
FARMS = C.FARMS.copy()[["farm", "lat", "lon"]]


_idx = {}


def nearest(lat2d, lon2d):
    key = lat2d.shape
    if key not in _idx:
        lon2d = np.where(lon2d > 180, lon2d - 360, lon2d)
        out = {}
        for f in FARMS.itertuples():
            d = (np.radians(lat2d - f.lat)) ** 2 + (np.cos(np.radians(f.lat)) * np.radians(lon2d - f.lon)) ** 2
            i = np.unravel_index(np.argmin(d), d.shape)
            out[f.farm] = (i, float(lat2d[i]), float(lon2d[i]), 6371 * float(np.sqrt(d[i])))
        _idx[key] = out
        for k, (i, la, lo, km) in out.items():
            print(f"  {k}: grid point {la:.3f} N {lo:.3f} E, {km:.1f} km from farm centre")
    return _idx[key]


SHORT = {"ws": "wind_speed", "wdir": "wind_direction", "si10": "wind_speed", "wdir10": "wind_direction"}


def extract(grib: Path) -> dict:
    """Nearest-point series per variable, reading the GRIB one field at a time (eccodes), so memory stays
    at a few MB whatever the file size. (cfgrib/xarray loaded whole multi-month files and ran out of memory.)"""
    import eccodes
    rows = {}
    idx = None
    with open(grib, "rb") as fh:
        while True:
            gid = eccodes.codes_grib_new_from_file(fh)
            if gid is None:
                break
            try:
                if idx is None:
                    lat = eccodes.codes_get_array(gid, "latitudes")
                    lon = eccodes.codes_get_array(gid, "longitudes")
                    ni, nj = eccodes.codes_get(gid, "Ni"), eccodes.codes_get(gid, "Nj")
                    pts = nearest(lat.reshape(nj, ni), lon.reshape(nj, ni))
                    idx = {farm: int(i[0] * ni + i[1]) for farm, (i, *_) in pts.items()}
                short = eccodes.codes_get(gid, "shortName")
                name = eccodes.codes_get(gid, "name")
                var = SHORT.get(short) or ("wind_direction" if "direction" in name.lower() else "wind_speed")
                d, t = eccodes.codes_get(gid, "validityDate"), eccodes.codes_get(gid, "validityTime")
                ts = pd.Timestamp(f"{d}{t:04d}")
                vals = eccodes.codes_get_values(gid)
                for farm, k in idx.items():
                    rows.setdefault(var, []).append((ts, farm, float(vals[k])))
            finally:
                eccodes.codes_release(gid)
    return {v: pd.DataFrame(r, columns=["time", "farm", "value"]) for v, r in rows.items()}


def save(parts: dict, months=None) -> None:
    for var, d in parts.items():
        if months is None:
            months = sorted(d.time.dt.to_period("M").unique())
        d = d.drop_duplicates(["farm", "time"])
        per = d.time.dt.to_period("M")
        for ym in months:
            sub = d[per == ym]
            if len(sub):
                sub.sort_values(["farm", "time"]).to_csv(OUT / f"points_{var}_{ym}.csv", index=False)


def block_job(months: list) -> str:
    import cdsapi
    client = cdsapi.Client(url=C.CDSAPI_URL,
                           key=C.cdsapi_key(), quiet=True)
    label = f"{months[0]}..{months[-1]}"
    todo_vars = [v for v in VARS if any(not (OUT / f"points_{v}_{m}.csv").exists() for m in months)]
    groups = [months]
    for attempt in range(4):
        try:
            for g in groups:
                years = sorted({str(m.year) for m in g})
                if len(years) > 1:          # a request is a year x month x day product: keep it in one year
                    raise ValueError("block spans two years")
                grib = OUT / f"tmp_{g[0]}_{len(g)}.grib"
                req = {"variable": todo_vars, "height_level": ["100_m"], "data_type": ["reanalysis"],
                       "product_type": ["analysis"], "year": years,
                       "month": [f"{m.month:02d}" for m in g],
                       "day": [f"{d:02d}" for d in range(1, (g[0].days_in_month if len(g) == 1 else 31) + 1)],
                       "time": TIMES, "data_format": "grib"}
                t0 = time.time()
                client.retrieve(DATASET, req, str(grib))
                t1 = time.time()
                save(extract(grib), g)
                for f in OUT.glob(grib.name + "*"):
                    f.unlink(missing_ok=True)
                print(f"  {g[0]}..{g[-1]} ({', '.join(todo_vars)}): waited+downloaded {(t1 - t0) / 3600:.1f} h, "
                      f"extracted {time.time() - t1:.0f} s", flush=True)
            return f"{label}: done"
        except Exception as e:
            msg = str(e)
            print(f"  {label}: {msg[:300]}", flush=True)
            if any(s_ in msg.lower() for s_ in ("cost", "too large", "limit", "two years")) and len(groups) == 1:
                groups = [[m] for m in months]
                print(f"  {label}: splitting into single months", flush=True)
            else:
                time.sleep(120)
    return f"{label}: FAILED"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2020-01")
    ap.add_argument("--end", default="2026-08")
    ap.add_argument("--months", type=int, default=3, help="months per request (within one calendar year)")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    try:
        import eccodes  # noqa: F401 - availability check
    except ImportError:
        sys.exit("eccodes missing: pip install eccodes")
    OUT.mkdir(parents=True, exist_ok=True)
    for f in sorted(OUT.glob("tmp_*.grib")):          # left by an interrupted run: extract, don't re-download
        if f.stat().st_size < 1e6:
            f.unlink(missing_ok=True); continue
        print(f"extracting leftover {f.name} ({f.stat().st_size / 1e9:.1f} GB) ...", flush=True)
        t0 = time.time()
        parts = extract(f)
        save(parts)
        print(f"  {', '.join(f'{k}: {len(v)} values' for k, v in parts.items())} in {time.time() - t0:.0f} s", flush=True)
        f.unlink(missing_ok=True)
    for f in OUT.glob("tmp_*"):
        f.unlink(missing_ok=True)
    months = [m for m in pd.period_range(a.start, a.end, freq="M")
              if any(not (OUT / f"points_{v}_{m}.csv").exists() for v in VARS)]
    blocks, cur = [], []
    for m in months:
        if cur and (len(cur) == a.months or m.year != cur[-1].year or m != cur[-1] + 1):
            blocks.append(cur); cur = []
        cur.append(m)
    if cur:
        blocks.append(cur)
    print(f"{len(months)} months still missing a variable -> {len(blocks)} requests of up to {a.months} months "
          f"(both variables), {a.workers} in the queue at a time", flush=True)
    for b in blocks:
        print(f"  {b[0]}..{b[-1]}")
    with ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(block_job, b) for b in blocks]
        for k, f in enumerate(as_completed(futs), 1):
            print(f"[{k}/{len(blocks)}] {f.result()}", flush=True)


if __name__ == "__main__":
    main()
