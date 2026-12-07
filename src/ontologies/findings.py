"""Findings: is a gap between two methods real, or noise?

`gaps`: a gap between two methods is the mean of paired per-unit loss differences (per true
feature, per probing task), so it has a standard error over units and a 95% interval. A gap
whose interval contains 0 would not survive another sample of units. Intervals are per pair;
the `verdict` is Holm-adjusted over every pair in the table (`p_holm` < 0.05), so comparing
many methods does not manufacture "real" gaps. Each fitted model is treated as fixed.

Each pipeline's compare node writes its table to `data/08_reporting/<pipeline>/findings.csv`;
`reference/` holds the tables of the frozen reference run (`scripts/freeze_reference.py`).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

REAL, NOISE = "real", "not distinguishable"
COLUMNS = ["worse", "better", "loss_worse", "loss_better", "gap", "ci_low", "ci_high"]
COLUMNS += ["p_value", "p_holm", "verdict", "units", "adjacent"]


def gaps(losses: dict[str, np.ndarray]) -> pd.DataFrame:
    """Every pair of methods: mean loss of `worse` minus `better`, with the 95% t-interval of
    the paired differences over units and the two-sided p-value, Holm-adjusted over all pairs
    (`p_holm`, which sets the verdict). `adjacent` marks neighbours on the leaderboard."""
    names = sorted(losses, key=lambda m: -float(np.mean(losses[m])))
    rows = []
    for i, worse in enumerate(names):
        for j in range(i + 1, len(names)):
            d = np.asarray(losses[worse], float) - np.asarray(losses[names[j]], float)
            n = len(d)
            se = d.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
            half = stats.t.ppf(0.975, n - 1) * se if n > 1 else np.nan
            gap = float(d.mean())
            p = float(2 * stats.t.sf(abs(gap) / se, n - 1)) if n > 1 and se > 0 else np.nan
            rows.append(
                {
                    "worse": worse,
                    "better": names[j],
                    "loss_worse": float(np.mean(losses[worse])),
                    "loss_better": float(np.mean(losses[names[j]])),
                    "gap": gap,
                    "ci_low": gap - half,
                    "ci_high": gap + half,
                    "p_value": p,
                    "units": n,
                    "adjacent": j == i + 1,
                }
            )
    out = pd.DataFrame(rows, columns=COLUMNS)
    out["p_holm"] = holm(out.p_value.to_numpy())
    out["verdict"] = np.where((out.p_holm < 0.05) & (out.gap > 0), REAL, NOISE)
    return out


def holm(p: np.ndarray) -> np.ndarray:
    """Holm-Bonferroni adjusted p-values (NaN stays NaN)."""
    p = np.asarray(p, float)
    out = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    q = p[ok]
    order = np.argsort(q)
    m = len(q)
    adj = np.maximum.accumulate((m - np.arange(m)) * q[order]).clip(max=1.0)
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out
