"""Protocol arithmetic only. No dataset access or authorization to open a holdout."""

import numpy as np
import pandas as pd
from scipy.stats import norm

PAIRS = ["P1", "P2", "P3", "P4"]


def primary_statistics(differences, calendar):
    """Monthly PeriodIndex calendar is supplied independently of observed rows."""
    if (
        not isinstance(calendar, pd.PeriodIndex)
        or calendar.freqstr != "M"
        or len(calendar) < 30
        or not np.all(np.diff(calendar.asi8) == 1)
    ):
        raise ValueError("Require a complete monthly calendar of at least 30 months")
    if (
        not differences.index.is_unique
        or not differences.columns.is_unique
        or not differences.index.isin(calendar).all()
        or not differences.columns.isin(PAIRS).all()
    ):
        raise ValueError("Unexpected month or contrast")
    panel = differences.reindex(index=calendar, columns=PAIRS)
    n = len(calendar)
    rng = np.random.default_rng(20261116)
    starts = rng.integers(0, n - 5, (2000, (n + 5) // 6))
    ix = (starts[:, :, None] + np.arange(6)).reshape(2000, -1)[:, :n]
    records = []
    for pair in PAIRS:
        x = panel[pair].to_numpy(dtype=float, na_value=np.nan)
        row = {
            "pair": pair,
            "n": np.isfinite(x).sum(),
            "reason": "",
            "mean": np.nan,
            "se": np.nan,
            "z": np.nan,
            "p": np.nan,
            "low": np.nan,
            "high": np.nan,
            "block_low": np.nan,
            "block_high": np.nan,
        }
        records.append(row)
        if not np.isfinite(x).all():
            row["reason"] = "incomplete"
            continue
        m = x.mean()
        u = x - m
        var = (
            u @ u + 2 * sum((1 - lag / 5) * (u[lag:] @ u[:-lag]) for lag in range(1, 5))
        ) / n**2
        if np.ptp(x) == 0 or not np.isfinite(var) or var <= 0:
            row["reason"] = "invalid_variance"
            continue
        se = np.sqrt(var)
        z = m / se
        margin = norm.ppf(0.975) * se
        lo, hi = np.quantile(x[ix].mean(axis=1), [0.025, 0.975])
        row.update(
            mean=m,
            se=se,
            z=z,
            p=2 * norm.sf(abs(z)),
            low=m - margin,
            high=m + margin,
            block_low=lo,
            block_high=hi,
        )
    result = pd.DataFrame(records).set_index("pair")
    ordered = result.p.fillna(1).sort_values()
    result["holm"] = (
        (ordered * np.arange(4, 0, -1)).cummax().clip(upper=1).where(result.p.notna())
    )
    return result
