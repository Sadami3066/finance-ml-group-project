"""Public-table conclusion audit: P2 time stability, alpha q-values, cost decay.

Reads only published CSV summaries; no stock-level data, no refit.
See records/decisions/018-conclusion-audit.md for the registered scope.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
DIAG = Path("output/report/forward/diagnostics")
HOLDOUT = Path("output/report/forward/holdout")
OUT = Path("output/report/forward/robustness")
COST_BPS = (0, 5, 10, 20, 50)


def hac_mean(x: pd.Series | np.ndarray, lags: int = 4) -> dict[str, float]:
    """Bartlett-kernel HAC test for a zero-mean monthly difference series.

    Matches the variance formula in Code.inference.primary_statistics.
    """
    values = np.asarray(x, dtype=float)
    n = values.size
    if n < lags + 2 or not np.isfinite(values).all():
        raise ValueError("A continuous finite series is required")
    mean = float(values.mean())
    centered = values - mean
    variance = (
        centered @ centered
        + 2.0
        * sum(
            (1.0 - lag / (lags + 1.0)) * (centered[lag:] @ centered[:-lag])
            for lag in range(1, lags + 1)
        )
    ) / n**2
    if not np.isfinite(variance) or variance <= 0:
        raise ValueError("Invalid HAC variance")
    se = float(np.sqrt(variance))
    z = mean / se
    return {
        "mean": mean,
        "hac_se": se,
        "hac_z": z,
        "hac_p": float(2.0 * norm.sf(abs(z))),
    }


def build_p2_time_stability(root: Path = ROOT) -> pd.DataFrame:
    """Holdout P2 mean IC difference by year and after removing influential months."""
    source = pd.read_csv(root / HOLDOUT / "differences.csv", dtype={"ym": str})
    x = source.set_index("ym")["P2"]
    if len(x) != 36 or not np.isfinite(x).all():
        raise ValueError("Expected 36 finite holdout months")
    order = x.sort_values(ascending=False).index
    specs = [
        ("full_holdout", x.index, "all 36 months"),
        ("year_2023", x.index[x.index.str[:4] == "2023"], "calendar year"),
        ("year_2024", x.index[x.index.str[:4] == "2024"], "calendar year"),
        ("year_2025", x.index[x.index.str[:4] == "2025"], "calendar year"),
        ("exclude_2023", x.index[x.index.str[:4] != "2023"], "months not in 2023"),
        (
            "exclude_2024_01_02",
            x.index[~x.index.isin(["202401", "202402"])],
            "drop stress months",
        ),
        ("drop_best_1", order[1:], "remove most positive P2 month"),
        ("drop_best_3", order[3:], "remove three most positive P2 months"),
        ("drop_best_5", order[5:], "remove five most positive P2 months"),
    ]
    rows = []
    for name, index, note in specs:
        sample = x.loc[index]
        rows.append(
            {
                "sample": name,
                "months": int(sample.size),
                "mean": float(sample.mean()),
                "wins": int((sample > 0).sum()),
                "tied": int((sample == 0).sum()),
                **{
                    key: value
                    for key, value in hac_mean(sample).items()
                    if key != "mean"
                },
                "note": note,
            }
        )
    out = pd.DataFrame(rows)
    # The full holdout row must reproduce the frozen P2 inference.
    ref = (
        pd.read_csv(root / HOLDOUT / "inference.csv")
        .set_index("pair")
        .loc["P2"]
    )
    full = out.iloc[0]
    np.testing.assert_allclose(full["mean"], ref["mean"], rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(full["hac_se"], ref["se"], rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(full["hac_z"], ref["z"], rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(full["hac_p"], ref["p"], rtol=1e-10, atol=1e-12)
    return out


def bh_qvalues(p: pd.Series) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values within one family."""
    values = np.asarray(p, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all():
        raise ValueError("Finite p-values required")
    if ((values < 0) | (values > 1)).any():
        raise ValueError("p-values outside [0, 1]")
    m = values.size
    order = np.argsort(values)
    ranked = values[order] * m / np.arange(1, m + 1)
    adjusted = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(adjusted, 1.0)
    return out


def build_alpha_fdr(root: Path = ROOT) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Attach within-period BH q-values to every diagnostic alpha row."""
    alpha = pd.read_csv(root / DIAG / "alpha_regression.csv")
    frames = []
    summaries = []
    for period, g in alpha.groupby("period", sort=True):
        frame = g.copy()
        frame["q_norm"] = bh_qvalues(frame["alpha_p_norm"])
        frame["q_t"] = bh_qvalues(frame["alpha_p_t"])
        frames.append(frame)
        significant = frame["alpha_p_norm"] < 0.05
        summaries.append(
            {
                "period": period,
                "tests": len(frame),
                "nominal_norm_lt_05": int(significant.sum()),
                "nominal_norm_lt_05_positive": int((significant & (frame["alpha_ann"] > 0)).sum()),
                "nominal_norm_lt_05_negative": int((significant & (frame["alpha_ann"] < 0)).sum()),
                "fdr_norm_lt_05": int((frame["q_norm"] < 0.05).sum()),
                "fdr_t_lt_05": int((frame["q_t"] < 0.05).sum()),
                "min_q_norm": float(frame["q_norm"].min()),
                "min_q_t": float(frame["q_t"].min()),
            }
        )
    columns = [
        "period",
        "weight",
        "bps",
        "factor_set",
        "spec",
        "score",
        "alpha",
        "alpha_ann",
        "alpha_se",
        "alpha_t",
        "alpha_p_norm",
        "alpha_p_t",
        "q_norm",
        "q_t",
    ]
    return (
        pd.concat(frames, ignore_index=True)[columns],
        pd.DataFrame(summaries),
    )


def build_cost_decay(root: Path = ROOT) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Holdout RF3-R3 and RF3-POOL net CAGR gaps across the fee grid."""
    costs = pd.read_csv(root / DIAG / "weighting_costs.csv")
    summary = pd.read_csv(root / DIAG / "weighting_summary.csv")
    costs = costs[costs["assumption"] == "median"]
    rows = []
    for (period, weight, bps), g in costs.groupby(
        ["period", "weight", "bps"], sort=True
    ):
        if period != "holdout" or bps not in COST_BPS:
            continue
        by_score = g.set_index("score")
        if not {"R3", "RF3", "POOL"}.issubset(by_score.index):
            raise ValueError("Missing score row")
        rf3 = by_score.loc["RF3"]
        r3 = by_score.loc["R3"]
        pool = by_score.loc["POOL"]
        rows.append(
            {
                "period": period,
                "weight": weight,
                "bps": int(bps),
                "rf3_cagr": float(rf3["cagr"]),
                "r3_cagr": float(r3["cagr"]),
                "pool_cagr": float(pool["cagr"]),
                "rf3_minus_r3_pp": float((rf3["cagr"] - r3["cagr"]) * 100),
                "rf3_minus_pool_pp": float((rf3["cagr"] - pool["cagr"]) * 100),
                "rf3_ir": float(rf3["ir"]),
                "r3_ir": float(r3["ir"]),
            }
        )
    out = pd.DataFrame(rows).sort_values(["weight", "bps"]).reset_index(drop=True)
    # Cross-check the 10bp rows against weighting_summary.
    ref = summary[
        (summary["period"] == "holdout")
        & (summary["bps"] == 10)
        & (summary["assumption"] == "median")
        & (summary["score"] == "RF3")
    ]
    for weight in ("EW", "VW"):
        value = out[(out["weight"] == weight) & (out["bps"] == 10)]["rf3_cagr"].item()
        expected = ref[ref["weight"] == weight]["cagr"].item()
        np.testing.assert_allclose(value, expected, rtol=1e-10, atol=1e-12)
    decay_rows = []
    for weight, g in out.groupby("weight", sort=True):
        g = g.set_index("bps")
        gap0 = g.loc[0, "rf3_minus_r3_pp"]
        gap50 = g.loc[50, "rf3_minus_r3_pp"]
        decay_rows.append(
            {
                "period": "holdout",
                "weight": weight,
                "gap_0bp_pp": float(gap0),
                "gap_50bp_pp": float(gap50),
                "share_of_0bp_gap_at_50bp": float(gap50 / gap0),
                "positive_all_grid": bool((g["rf3_minus_r3_pp"] > 0).all()),
            }
        )
    return out, pd.DataFrame(decay_rows)


def build(root: Path = ROOT) -> dict[str, pd.DataFrame]:
    alpha, alpha_summary = build_alpha_fdr(root)
    cost, cost_summary = build_cost_decay(root)
    return {
        "p2_time_stability": build_p2_time_stability(root),
        "alpha_fdr": alpha,
        "alpha_fdr_summary": alpha_summary,
        "cost_decay": cost,
        "cost_decay_summary": cost_summary,
    }


def csv_text(frame: pd.DataFrame) -> str:
    return frame.to_csv(index=False, float_format="%.12g", lineterminator="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true", help="write the five CSVs")
    action.add_argument("--check", action="store_true", help="verify checked-in CSVs")
    args = parser.parse_args()
    tables = build()
    out = ROOT / OUT
    if args.write:
        out.mkdir(parents=True, exist_ok=True)
        for name, frame in tables.items():
            (out / f"{name}.csv").write_text(csv_text(frame), encoding="utf-8")
        print(f"Wrote {len(tables)} tables to {OUT}")
    else:
        for name, frame in tables.items():
            path = out / f"{name}.csv"
            if path.read_text(encoding="utf-8") != csv_text(frame):
                raise SystemExit(f"Refresh with --write: {path}")
        print(f"OK: {len(tables)} conclusion-audit tables")


if __name__ == "__main__":
    main()
