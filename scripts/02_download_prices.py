"""GB power prices from Elexon (no key), needed to drop negative-price hours.

    python scripts/02_download_prices.py --start 2019-01 --end 2026-10

1. MID  market index price per settlement period (APX/EPEX and N2EX providers)
        -> <data_dir>/raw/prices/mid/YYYY-MM.csv            (one request per month)
2. System (imbalance) prices, one request per day
        -> <data_dir>/raw/prices/system/YYYY-MM.csv
Resumable: months already on disk are skipped. Prints a progress line per month.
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
OUT = C.RAW / "prices"


def get_json(path, params=None, tries=5):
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
            raise RuntimeError(f"{r.status_code}: {r.text[:400]}")
        js = r.json()
        return js.get("data", js) if isinstance(js, dict) else js
    raise RuntimeError(f"failed after {tries} tries: {path} {params}")


def mid(periods) -> None:
    folder = OUT / "mid"
    folder.mkdir(parents=True, exist_ok=True)
    for p in periods:
        target = folder / f"{p}.csv"
        if target.exists():
            continue
        t0, t1 = p.start_time, (p + 1).start_time
        data = get_json("/datasets/MID/stream", [("from", t0.strftime("%Y-%m-%dT00:00Z")),
                                                 ("to", t1.strftime("%Y-%m-%dT00:00Z"))])
        df = pd.DataFrame(data)
        if df.empty:
            print(f"mid {p}: no data", file=sys.stderr)
            continue
        df.to_csv(target, index=False)
        print(f"mid {p}: {len(df):>6} rows", flush=True)


def system(periods) -> None:
    folder = OUT / "system"
    folder.mkdir(parents=True, exist_ok=True)
    for p in periods:
        target = folder / f"{p}.csv"
        if target.exists():
            continue
        frames = []
        for d in pd.date_range(p.start_time, p.end_time.normalize()):
            print(f"\rsystem {p}: {d:%d} ...", end="", flush=True)
            data = get_json(f"/balancing/settlement/system-prices/{d:%Y-%m-%d}")
            if data:
                frames.append(pd.DataFrame(data))
            time.sleep(0.1)
        if not frames:
            print(f"\rsystem {p}: no data", file=sys.stderr)
            continue
        df = pd.concat(frames, ignore_index=True)
        df.to_csv(target, index=False)
        print(f"\rsystem {p}: {len(df):>6} rows", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2019-01")
    ap.add_argument("--end", default="2026-10")
    ap.add_argument("--only", choices=["mid", "system"])
    a = ap.parse_args()
    periods = pd.period_range(a.start, a.end, freq="M")
    if a.only != "system":
        mid(periods)
    if a.only != "mid":
        system(periods)


if __name__ == "__main__":
    main()
