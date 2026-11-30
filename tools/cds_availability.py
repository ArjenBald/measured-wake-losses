"""Which months of a CDS dataset are available? Asks the CDS 'constraints' endpoint (CDS key from config/local.toml or CDSAPI_KEY).

    python tools/cds_availability.py                       # CERRA height levels, 100 m wind, 2022-2026
    python tools/cds_availability.py --years 2020 2021
"""
import argparse
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402

API = "https://cds.climate.copernicus.eu/api/retrieve/v1/processes/{}/constraints"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="reanalysis-cerra-height-levels")
    ap.add_argument("--years", nargs="+", default=["2022", "2023", "2024", "2025", "2026"])
    a = ap.parse_args()
    s = requests.Session()
    s.headers["PRIVATE-TOKEN"] = C.cdsapi_key()
    base = {"variable": ["wind_speed", "wind_direction"], "height_level": ["100_m"],
            "data_type": ["reanalysis"], "product_type": ["analysis"]}
    for y in a.years:
        r = s.post(API.format(a.dataset), json={"inputs": {**base, "year": [y]}}, timeout=60)
        if r.status_code != 200:
            print(f"{y}: HTTP {r.status_code} {r.text[:300]}")
            continue
        c = r.json()
        months = sorted(c.get("month", []))
        print(f"{y}: months {months if months else 'none'}")
        if y == a.years[-1] and not months:
            print(json.dumps(c)[:500])


if __name__ == "__main__":
    sys.exit(main())
