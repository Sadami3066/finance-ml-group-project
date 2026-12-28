"""Describe validation results without claiming confirmatory inference."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .models import SCORES, rank_ic
from .panel import Y
from .portfolio import simulate
from .sources import digest


def metrics(d, v, out):
    full = d[d.split.eq("validation")].rename(columns={"ep_neutral_z": "EP_wide"})
    ic = rank_ic(v, SCORES).join(rank_ic(full, ["EP_wide"]), how="outer")
    if ic.shape != (36, 7) or ic.isna().any().any():
        raise ValueError("Incomplete paired IC")
    ic.to_csv(out / "monthly_ic.csv")
    ic.groupby(ic.index.str[:4]).mean().to_csv(out / "yearly_ic.csv")
    diffs = pd.DataFrame(
        {
            "add_roe": ic.RIDGE2 - ic.RIDGE1,
            "add_mom": ic.RIDGE3 - ic.RIDGE2,
            "both": ic.RIDGE3 - ic.RIDGE1,
            "nonlinear": ic.RF3 - ic.RIDGE3,
            "sample_change": ic.EP - ic.EP_wide,
        }
    )
    diffs.to_csv(out / "paired_ic.csv")
    s = pd.DataFrame(
        {
            "n": ic.count(),
            "rank_ic": ic.mean(),
            "std": ic.std(),
            "positive": (ic > 0).mean(),
            "icir": ic.mean() / ic.std().replace(0, np.nan),
        }
    )
    pred = ["HISTMEAN", "RIDGE1", "RIDGE2", "RIDGE3", "RF3"]
    paired = v[v[Y].notna()]
    monthly = paired[pred].sub(paired[Y], axis=0).pow(2).groupby(paired.ym).mean()
    monthly.to_csv(out / "monthly_mse.csv")
    mse = monthly.mean()
    s = s.join(mse.rename("mse"), how="outer")
    s["r2_vs_hist"] = 1 - s.mse / mse.HISTMEAN if mse.HISTMEAN else np.nan
    s.to_csv(out / "metrics.csv")
    groups = []
    for sample, c in [(full, "EP_wide"), *[(v, k) for k in SCORES]]:
        # Assign groups before observing y. Stable ticker order only breaks ties.
        sample = sample.sort_values(["ym", c, "ts_code"])
        g = sample.groupby("ym")
        q = (g.cumcount() * 5 // g.ym.transform("size")) + 1
        res = (
            sample.assign(q=q)
            .groupby(["ym", "q"])[Y]
            .agg(["size", "count", "mean"])
            .reset_index()
        )
        groups.append(res.assign(score=c))
    pd.concat(groups, ignore_index=True).to_csv(out / "quintiles.csv", index=False)
    return s


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    args = parser.parse_args()
    if not args.run.isidentifier():
        raise ValueError("Invalid directory name")
    src = Path("runs") / args.run
    out = src / "evaluation"
    out.mkdir(exist_ok=False)
    spec = Path("configs/research_spec.yaml")

    if json.loads((src / "inputs.json").read_text(encoding="utf-8"))["files"][str(spec)] != digest(
        spec.read_bytes()
    ):
        raise ValueError("Config changed, use a new training run")
    cfg = yaml.safe_load(spec.read_text(encoding="utf-8"))
    d = pd.read_parquet(src / "development.parquet")
    v = pd.read_parquet(src / "scores.parquet")
    if d.ym.max() > "202212" or v.ym.max() > "202212" or v.ym.min() < "202001":
        raise ValueError("Validation window only")
    print(metrics(d, v, out).to_string(), flush=True)
    s = simulate(v, cfg, out)
    print(s.query('bps == 10 & assumption=="median"').to_string(index=False))
    # Full key list stays local. Identify affected strategies before any imputation.
    unknown = v.loc[
        v[Y].isna(), ["ym", "ts_code", "t_signal", "t_enter", "t_exit"]
    ].copy()
    positions = pd.read_parquet(out / "ideal_targets.parquet")
    positions = positions[positions.score != "POOL_EW"].copy()
    positions["portfolio"] = positions.score + "_" + positions.policy
    affected = positions.groupby(["ym", "ts_code"]).portfolio.agg("|".join)
    unknown = unknown.join(affected, on=["ym", "ts_code"])
    unknown["portfolio"] = unknown.portfolio.fillna("POOL_EW_only")
    unknown["cause"] = "unverified"
    unknown.to_csv(out / "missing_labels.csv", index=False)
    files = [
        Path("Code/report.html"),
        *Path("Code").glob("*.py"),
        *src.glob("*.parquet"),
        *src.glob("*.csv"),
        *src.glob("*.json"),
        *out.glob("*.csv"),
        *out.glob("*.parquet"),
    ]
    (out / "checksums.json").write_text(
        json.dumps({str(f): digest(f.read_bytes()) for f in files}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
