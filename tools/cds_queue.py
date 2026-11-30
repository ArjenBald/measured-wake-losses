"""Show and clean the user's CDS request queue (CDS key from config/local.toml or CDSAPI_KEY).

    python tools/cds_queue.py            # list requests that are not finished
    python tools/cds_queue.py --cancel   # cancel all queued/running ones
    python tools/cds_queue.py --job b2fb7c2a   # cancel one request (ID prefix as listed)

Needed when old requests block the queue ("Maximum number queued requests ... reached").
"""
import argparse
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import config as C  # noqa: E402

API = "https://cds.climate.copernicus.eu/api/retrieve/v1"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cancel", action="store_true")
    ap.add_argument("--job", help="cancel only the unfinished request whose ID starts with this")
    a = ap.parse_args()
    s = requests.Session()
    s.headers["PRIVATE-TOKEN"] = C.cdsapi_key()

    # last 30 requests whatever their status (status filters changed on the CDS side -> 422)
    r = s.get(f"{API}/jobs", params={"limit": 30, "sortby": "-created"}, timeout=60)
    if r.status_code == 422:
        r = s.get(f"{API}/jobs", params={"limit": 30}, timeout=60)
    r.raise_for_status()
    alljobs = r.json().get("jobs", [])
    print("last requests:")
    for j in alljobs:
        print(f"  {j.get('jobID', '')[:8]}  {j.get('processID', ''):38s} {j.get('status', ''):10s} "
              f"created {str(j.get('created', ''))[:19]}  started {str(j.get('started', ''))[:19]}  "
              f"finished {str(j.get('finished', ''))[:19]}")
    jobs = [j for j in alljobs if j.get("status") in ("accepted", "running")]
    print(f"{len(jobs)} unfinished (accepted/running)")
    if a.job:
        jobs = [j for j in jobs if j["jobID"].startswith(a.job)]
        if len(jobs) != 1:
            sys.exit(f"{len(jobs)} unfinished requests match {a.job!r} - nothing cancelled")
    elif not a.cancel:
        return
    for j in jobs:
        r = s.delete(f"{API}/jobs/{j['jobID']}", timeout=60)
        print(f"  cancel {j['jobID']}: {r.status_code}")


if __name__ == "__main__":
    sys.exit(main())
