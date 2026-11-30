"""Estimators on weekly sums of actual and expected output.

gap      = actual/expected in the exposure sectors minus actual/expected in all other sectors
DiD      = gap(post) - gap(pre) at the treated farm
triple   = DiD at the treated farm minus the same DiD at the pooled control farms
Inference: moving-block bootstrap over calendar weeks (default 2-week blocks), resampling the same blocks for
the treated farm and the controls, so common weather is kept together.
"""
import numpy as np
import pandas as pd

from . import config as C
from .expected import prepare

RNG = np.random.default_rng(2026)


def weekly(h: pd.DataFrame) -> pd.DataFrame:
    """Week x {up, other} sums of actual and expected energy (capacity-weighted CF), indexed by week start."""
    x = h.assign(cfw=h.cf * h.capacity_mw, expw=h.exp * h.capacity_mw)
    w = x.groupby(["week", "grp"])[["cfw", "expw"]].sum().unstack(fill_value=0)
    w.index = w.index.start_time
    return w


def weekly_tables(p: pd.DataFrame, farms: list, pre: tuple, upwind: list, **kw) -> dict:
    return {f: weekly(prepare(p, f, pre, upwind, **kw)) for f in farms}


def pool(tables: dict, farms: list, index) -> pd.DataFrame:
    return sum(tables[f].reindex(index, fill_value=0) for f in farms)


def gap(w: pd.DataFrame) -> float:
    s = w.sum()
    return s[("cfw", "up")] / s[("expw", "up")] - s[("cfw", "other")] / s[("expw", "other")]


def windows(idx: pd.DatetimeIndex, a, b) -> pd.DatetimeIndex:
    return idx[(idx >= pd.Timestamp(a)) & (idx < pd.Timestamp(b))]


def _blocks(index: pd.DatetimeIndex, weeks: int) -> np.ndarray:
    return ((index - index.min()).days // (7 * weeks)).values


def block_boot(stat, A, B, weeks: int = 2, n: int = C.N_BOOT, rng=RNG):
    """Moving-block bootstrap of stat(weeks_a, weeks_b) over the week-start indexes A and B.
    Returns (point, ci95_lo, ci95_hi)."""
    pt = stat(A, B)
    ba, bb = _blocks(A, weeks), _blocks(B, weeks)
    ua, ub = np.unique(ba), np.unique(bb)
    ga = {u: A[ba == u] for u in ua}
    gb = {u: B[bb == u] for u in ub}
    draws = []
    for _ in range(n):
        ia = pd.DatetimeIndex(np.concatenate([ga[u] for u in rng.choice(ua, len(ua))]))
        ib = pd.DatetimeIndex(np.concatenate([gb[u] for u in rng.choice(ub, len(ub))]))
        draws.append(stat(ia, ib))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return pt, lo, hi


def boot(h1: pd.DataFrame, ct: pd.DataFrame | None, A, B, weeks: int = 2, n: int = C.N_BOOT, rng=RNG):
    """Change B vs A of the gap at h1 (DiD), net of the same at ct if given (triple difference).
    Returns (point, ci95_lo, ci95_hi)."""
    def stat(ia, ib):
        d1 = gap(h1.loc[ib]) - gap(h1.loc[ia])
        return d1 if ct is None else d1 - (gap(ct.loc[ib]) - gap(ct.loc[ia]))
    return block_boot(stat, A, B, weeks, n, rng)


def row(label: str, est: tuple, **extra) -> dict:
    pt, lo, hi = est
    return {"specification": label, "estimate_pp": round(100 * pt, 1), "ci95_lo": round(100 * lo, 1),
            "ci95_hi": round(100 * hi, 1), **extra}


def halfyear_event_study(h1: pd.DataFrame, ct: pd.DataFrame | None, pre: tuple, start: str, end: str,
                         ramp: tuple | None = None, n: int = 500, weeks: int = 2) -> pd.DataFrame:
    """Each half-year against the whole pre window (pre half-years included, as a pre-trend check)."""
    idx = h1.index
    A = windows(idx, *pre)
    rows = []
    for s in pd.date_range(start, end, freq="6MS"):
        B = windows(idx, s, s + pd.DateOffset(months=6))
        if ramp is not None:
            B = B[(B < pd.Timestamp(ramp[0])) | (B >= pd.Timestamp(ramp[1]))]
        if len(B) < 8:
            continue
        pt, lo, hi = boot(h1, ct, A, B, weeks=weeks, n=n)
        rows.append({"half_year": f"{s:%Y}-H{1 + (s.month > 6)}", "pre_event": s < pd.Timestamp(pre[1]),
                     "coef_pp": round(100 * pt, 1), "ci95_lo": round(100 * lo, 1), "ci95_hi": round(100 * hi, 1),
                     "weeks": len(B)})
    return pd.DataFrame(rows)
