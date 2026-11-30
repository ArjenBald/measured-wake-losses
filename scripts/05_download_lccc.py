"""Download LCCC 'Actual CfD Generation and avoided GHG emissions' (daily, per CfD unit) for Hornsea 1
(INV-HOR-001/002/003) and Moray East from the LCCC data portal (CKAN datastore API).

The bulk /datastore/dump endpoint answers 403, so rows are pulled page by page with datastore_search,
full-text query per farm name, and filtered on Name_of_CfD_Unit.
Fields include Strike_Price_GBP_Per_MWh, Market_Reference_Price_GBP_Per_MWh, CFD_Generation_MWh, CFD_Payments_GBP.

Usage:  python scripts/05_download_lccc.py
Writes: <data_dir>/raw/lccc/cfd_actuals_daily.csv
"""
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402

API = "https://dp.lowcarboncontracts.uk/api/3/action/datastore_search"
RID = "37d1bef4-55d7-4b8e-8a47-1d24b123a20e"
TERMS = ["Hornsea", "Moray"]
OUT = C.RAW / "lccc"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "measured-wake-losses research (python-requests)"
PAGE = 5000


def pull(term: str) -> pd.DataFrame:
    rows, offset = [], 0
    while True:
        for attempt in range(5):
            try:
                r = S.get(API, params={"resource_id": RID, "q": term, "limit": PAGE, "offset": offset,
                                       "sort": "_id asc"}, timeout=120)
                r.raise_for_status()
                break
            except requests.RequestException as e:
                print(f"  retry {attempt + 1}: {e}"); time.sleep(5 * (attempt + 1))
        else:
            raise SystemExit(f"giving up on {term} at offset {offset}")
        res = r.json()["result"]
        recs = res["records"]
        rows += recs
        print(f"  {term}: {len(rows)} / {res.get('total')}")
        if len(recs) < PAGE:
            break
        offset += PAGE
    d = pd.DataFrame(rows)
    return d[d.Name_of_CfD_Unit.str.contains(term, case=False, na=False)]


def main():
    d = pd.concat([pull(t) for t in TERMS], ignore_index=True).drop_duplicates("_id")
    d = d.drop(columns=[c for c in d.columns if c.startswith("rank")], errors="ignore")
    d.to_csv(OUT / "cfd_actuals_daily.csv", index=False)
    print(f"\nwrote {OUT / 'cfd_actuals_daily.csv'}: {len(d)} rows")
    print(d.groupby(["CfD_ID", "Name_of_CfD_Unit"]).Settlement_Date.agg(["min", "max", "size"]).to_string())


if __name__ == "__main__":
    sys.exit(main())
