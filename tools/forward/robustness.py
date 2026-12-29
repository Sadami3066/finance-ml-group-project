"""Public-table robustness checks for the 016 diagnostics.

These checks use only published CSV summaries: no stock-level inputs and no refit.
See records/decisions/017-robustness.md for the registered scope.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, spearmanr

ROOT = Path(__file__).resolve().parents[2]
DIAG = Path("output/report/forward/diagnostics")
FORWARD = Path("output/report/forward")
PERIODS = ("development", "holdout")
BLOCK_MONTHS = 6
DRAWS = 2000
SEED = 42


def block_bootstrap_means(
    x: pd.Series | np.ndarray,
    block: int = BLOCK_MONTHS,
    draws: int = DRAWS,
    seed: int = SEED,
) -> np.ndarray:
    """Non-circular moving-block means, matching Code.forward_eval.paired."""
    values = np.asarray(x, dtype=float)
    if values.ndim != 1 or values.size < block or not np.isfinite(values).all():
        raise ValueError("A continuous, finite monthly series is required")
    rng = np.random.default_rng(seed)
    count = int(np.ceil(values.size / block))
    starts = rng.integers(0, values.size - block + 1, (draws, count))
    ix = (starts[:, :, None] + np.arange(block)).reshape(draws, -1)[:, : values.size]
    return values[ix].mean(axis=1)


def paired_summary(x: pd.Series) -> dict[str, float | int]:
    """Same descriptive fields and block draws as the frozen paired tables."""
    values = np.asarray(x, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all() or values.size == 0:
        raise ValueError("A finite paired series is required")
    draws = block_bootstrap_means(values)
    low, high = np.quantile(draws, [0.025, 0.975])
    return {
        "mean": values.mean(),
        "wins": int((values > 0).sum()),
        "tied": int((values == 0).sum()),
        "without_best": (values.sum() - values.max()) / (values.size - 1),
        "low": low,
        "high": high,
    }


def build_mechanism_stability(root: Path = ROOT) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare 016 mechanism quintiles between development and holdout."""
    source = pd.read_csv(root / DIAG / "mechanism_1d.csv")
    keys = ["feature", "quintile"]
    values = ["realized_ret", "r3_top20_share", "rf3_top20_share"]
    parts = {}
    for period, suffix in (("development", "dev"), ("holdout", "holdout")):
        frame = source[source["period"] == period].set_index(keys)[values]
        parts[suffix] = frame.rename(columns={c: f"{c}_{suffix}" for c in values})
    if not parts["dev"].index.equals(parts["holdout"].index):
        raise ValueError("Development and holdout mechanism buckets differ")
    wide = parts["dev"].join(parts["holdout"])
    for suffix in ("dev", "holdout"):
        wide[f"rf3_minus_r3_share_{suffix}"] = (
            wide[f"rf3_top20_share_{suffix}"] - wide[f"r3_top20_share_{suffix}"]
        )
    wide = wide.reset_index()
    wide = wide[
        [
            "feature",
            "quintile",
            "realized_ret_dev",
            "realized_ret_holdout",
            "r3_top20_share_dev",
            "r3_top20_share_holdout",
            "rf3_top20_share_dev",
            "rf3_top20_share_holdout",
            "rf3_minus_r3_share_dev",
            "rf3_minus_r3_share_holdout",
        ]
    ]
    rows = []
    for feature, g in wide.groupby("feature", sort=True):
        dev = g[g["quintile"] == 5].iloc[0]
        dev_peak = g.loc[g["realized_ret_dev"].idxmax(), "quintile"]
        holdout_peak = g.loc[g["realized_ret_holdout"].idxmax(), "quintile"]
        rows.append(
            {
                "feature": feature,
                "peak_quintile_dev": int(dev_peak),
                "peak_quintile_holdout": int(holdout_peak),
                "q5_minus_peak_dev": dev["realized_ret_dev"]
                - g["realized_ret_dev"].max(),
                "q5_minus_peak_holdout": dev["realized_ret_holdout"]
                - g["realized_ret_holdout"].max(),
                "rf3_minus_r3_q5_share_dev": dev["rf3_minus_r3_share_dev"],
                "rf3_minus_r3_q5_share_holdout": dev["rf3_minus_r3_share_holdout"],
                "quintile_return_spearman": spearmanr(
                    g["realized_ret_dev"], g["realized_ret_holdout"]
                ).statistic,
            }
        )
    return wide, pd.DataFrame(rows)


def build_weighting_pairs(root: Path = ROOT) -> pd.DataFrame:
    """Paired RF3-R3 monthly net returns under EW and VW in both periods."""
    monthly = pd.read_csv(
        root / DIAG / "weighting_monthly.csv", dtype={"ym": str}
    )
    rows = []
    for period in PERIODS:
        for weight in ("EW", "VW"):
            frame = monthly[
                (monthly["period"] == period)
                & (monthly["weight"] == weight)
                & (monthly["bps"] == 10)
                & (monthly["assumption"] == "median")
            ]
            paths = frame.pivot(index="ym", columns="score", values="ret")
            if len(paths) != 36:
                raise ValueError("Expected 36 monthly paths")
            rows.append(
                {
                    "period": period,
                    "weight": weight,
                    "left": "RF3",
                    "right": "R3",
                    **paired_summary(paths["RF3"] - paths["R3"]),
                }
            )
    out = pd.DataFrame(rows)
    # EW rows must reproduce the frozen primary P3_sim series.
    for period in PERIODS:
        reference = (
            pd.read_csv(root / FORWARD / period / "paired.csv")
            .set_index("pair")
            .loc["P3_sim"]
        )
        row = out[(out["period"] == period) & (out["weight"] == "EW")].iloc[0]
        for key in ("mean", "wins", "tied", "without_best", "low", "high"):
            np.testing.assert_allclose(row[key], reference[key], rtol=1e-9, atol=1e-12)
    return out


def build_alpha_intervals(root: Path = ROOT) -> pd.DataFrame:
    """Normal HAC intervals and approximate 80% power MDEs for holdout alpha."""
    alpha = pd.read_csv(root / DIAG / "alpha_regression.csv")
    selected = alpha[
        (alpha["period"] == "holdout")
        & (alpha["bps"] == 10)
        & (alpha["factor_set"] == "VW")
        & (alpha["spec"] == "three_factor")
    ].copy()
    if selected.empty:
        raise ValueError("No matching holdout alpha rows")
    np.testing.assert_allclose(
        selected["alpha_ann"], selected["alpha"] * 12, rtol=1e-9, atol=1e-12
    )
    z = norm.ppf(0.975)
    power_z = norm.ppf(0.8)
    selected["alpha_se_ann"] = selected["alpha_se"] * 12
    selected["ci_low"] = selected["alpha_ann"] - z * selected["alpha_se_ann"]
    selected["ci_high"] = selected["alpha_ann"] + z * selected["alpha_se_ann"]
    selected["mde_80_ann"] = (z + power_z) * selected["alpha_se_ann"]
    columns = [
        "period",
        "weight",
        "score",
        "alpha_ann",
        "alpha_se_ann",
        "ci_low",
        "ci_high",
        "alpha_t",
        "alpha_p_norm",
        "alpha_p_t",
        "mde_80_ann",
        "r2",
    ]
    return selected[columns].reset_index(drop=True)


def build(root: Path = ROOT) -> dict[str, pd.DataFrame]:
    mechanism, summary = build_mechanism_stability(root)
    return {
        "mechanism_stability": mechanism,
        "mechanism_stability_summary": summary,
        "weighting_pairs": build_weighting_pairs(root),
        "alpha_intervals": build_alpha_intervals(root),
    }


def csv_text(frame: pd.DataFrame) -> str:
    return frame.to_csv(index=False, float_format="%.12g", lineterminator="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true", help="write the four CSVs")
    action.add_argument("--check", action="store_true", help="verify checked-in CSVs")
    args = parser.parse_args()
    tables = build()
    out = ROOT / DIAG
    if args.write:
        for name, frame in tables.items():
            (out / f"{name}.csv").write_text(csv_text(frame), encoding="utf-8")
        print(f"Wrote {len(tables)} tables to {DIAG}")
    else:
        for name, frame in tables.items():
            path = out / f"{name}.csv"
            if path.read_text(encoding="utf-8") != csv_text(frame):
                raise SystemExit(f"Refresh with --write: {path}")
        print(f"OK: {len(tables)} public-table robustness tables")


if __name__ == "__main__":
    main()
