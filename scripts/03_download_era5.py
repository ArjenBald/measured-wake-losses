"""ERA5 hourly weather at the case farms (Copernicus CDS; key from config/local.toml or CDSAPI_KEY).

Uses the CDS dataset "ERA5 hourly time-series data on single levels" (reanalysis-era5-single-levels-timeseries):
the same ERA5 0.25 deg data, served from a cloud archive built for long series at single points. One request
per farm returns 2019-2026 in one CSV within minutes, instead of hundreds of monthly grid requests that sit in
the busy queue of the gridded dataset.

    python scripts/03_download_era5.py                 # all farms, 2019-01-01 .. 2026-10-31
    python scripts/03_download_era5.py --farms hornsea1

Output: <data_dir>/raw/era5/points/<farm>.csv (or .zip if CDS packs it). Requests go strictly one at a time.
The location is snapped by CDS to the nearest 0.25 deg grid point. ERA5 has no wind farms in it,
so the expected output built from it contains no neighbour wakes.
"""
import argparse
import sys
import time
from pathlib import Path

import cdsapi

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402

OUT = C.RAW / "era5/points"
DATASET = "reanalysis-era5-single-levels-timeseries"

# Farm centres (deg N, deg E) used for the ERA5 point; CDS snaps them to the 0.25 deg grid.
FARMS = {
    "hornsea1":   (53.89, 1.79),
    "hornsea2":   (53.97, 1.60),
    "moray_east": (58.19, -2.72),
    "moray_west": (58.10, -3.10),
    "walney12":   (54.04, -3.52),
    "walney_ext": (54.09, -3.73),
    "wods":       (53.98, -3.46),
    "westermost_rough": (53.80, 0.15),   # North Sea controls, ~100 km west of Hornsea
    "humber_gateway":   (53.64, 0.29),
}
VARIABLES = [
    "100m_u_component_of_wind", "100m_v_component_of_wind",
    "10m_u_component_of_wind", "10m_v_component_of_wind",   # 10 m vs 100 m: shear, a stability proxy
    "2m_temperature", "sea_surface_temperature",            # air-sea temperature difference: stability
    "surface_pressure",                                     # air density with 2 m temperature
    "boundary_layer_height",
]
QUEUE_FULL = "Maximum number queued"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2019-01-01")
    ap.add_argument("--end", default="2026-10-31")
    ap.add_argument("--farms", nargs="*", default=list(FARMS), choices=list(FARMS))
    a = ap.parse_args()

    client = cdsapi.Client(url=C.CDSAPI_URL,
                           key=C.cdsapi_key(), quiet=True)
    OUT.mkdir(parents=True, exist_ok=True)

    for farm in a.farms:
        if any(OUT.glob(f"{farm}.*")) and not any(OUT.glob(f"{farm}.part")):
            continue
        lat, lon = FARMS[farm]
        request = {
            "variable": VARIABLES,
            "location": {"latitude": lat, "longitude": lon},
            "date": [f"{a.start}/{a.end}"],
            "data_format": "csv",
        }
        print(f"{farm}: requesting {a.start}..{a.end} at {lat}N {lon}E ...", flush=True)
        tmp = OUT / f"{farm}.part"
        for attempt in range(1, 13):
            try:
                result = client.retrieve(DATASET, request)
                break
            except Exception as exc:
                if QUEUE_FULL not in str(exc):
                    print(f"{farm}: FAILED {str(exc)[:400]}", file=sys.stderr, flush=True)
                    result = None
                    break
                print(f"  queue full, retry {attempt}/12 in 5 min", flush=True)
                time.sleep(300)
        else:
            result = None
        if result is None:
            continue
        result.download(str(tmp))
        kind = "zip" if tmp.read_bytes()[:2] == b"PK" else "csv"
        target = OUT / f"{farm}.{kind}"
        tmp.replace(target)
        print(f"{farm}: {target.name} {target.stat().st_size / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
