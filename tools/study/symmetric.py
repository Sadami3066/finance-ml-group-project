"""Development-only (<=202212) sensitivity check: symmetric industry+size neutralization.

Orthogonalizes ROE and MOM against historical industry dummies and log market cap
before winsorization and standardization, matching the instructor-neutralized EP.
Strictly excludes 2023-2025 holdout months.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from Code.forward_eval import paired
from Code.forward_fit import DEV, FORESTS, KEY, RIDGES, SPEC, X, Y, choose, fold, forest
from Code.models import rank_ic
from Code.portfolio import simulate
from tools.models.fit import BASE, panel
from tools.study.cross_controls import residual

COST = SPEC["costs"]["primary_cost_bps"]


def symmetric_panel(base_root=BASE):
    """Build <=202212 panel where ROE and MOM undergo industry+size residualization."""
    p = panel(base_root).copy()
    if p.ym.max() != "202212":
        raise ValueError("Holdout months are strictly forbidden in symmetric sensitivity")
    p["ln_mv"] = np.log(p.total_mv)
    # Orthogonalize raw roe and mom_open against historical industry + log market cap each month.
    orth = pd.concat(
        [residual(g, ["roe", "mom_open"]) for _, g in p.groupby("ym", sort=True)]
    )
    for raw_col, z_col in [("roe", "z_roe"), ("mom_open", "z_mom")]:
        x = orth[raw_col]
        g = x.groupby(p.ym)
        clipped = x.clip(g.transform("quantile", q=0.01), g.transform("quantile", q=0.99))
        gc = clipped.groupby(p.ym)
        p[z_col] = (clipped - gc.transform("mean")) / gc.transform("std", ddof=0)
    if not np.isfinite(p[X]).all(axis=None):
        raise ValueError("Non-finite symmetric standardized features")
    return p


def run(private_out, public_out, workers=8):
    if not private_out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private directory required for raw predictions")
    private_out.mkdir(parents=True)
    public_out.mkdir(parents=True, exist_ok=True)

    p = symmetric_panel()
    folds = {y: fold(p, y) for y in range(DEV["inner_start"], 2023)}
    grid = [*RIDGES, *FORESTS]
    grid_scores = p.loc[p.ym >= str(DEV["inner_start"]) + "01", KEY].copy()

    for year, (tr, va, w) in folds.items():
        for k, a in RIDGES.items():
            m = Ridge(alpha=a).fit(tr[X], tr[Y], sample_weight=w)
            grid_scores.loc[va.index, k] = m.predict(va[X])

    def fit_rf(pair):
        year, k = pair
        tr, va, w = folds[year]
        pred, _ = forest(k, tr, va, w, X)
        return year, k, pred

    with threadpool_limits(limits=1), ThreadPoolExecutor(max_workers=workers) as pool:
        for year, k, pred in pool.map(fit_rf, product(folds, FORESTS)):
            grid_scores.loc[folds[year][1].index, k] = pred
            print("sym", year, k, flush=True)

    grid_scores["EP"] = p.z_ep
    grid_scores["EQ3"] = p[X].mean(axis=1)
    ic = rank_ic(grid_scores.assign(**{Y: p[Y]}), grid + ["EP", "EQ3"])
    dates = p.groupby("ym").t_exit.max()

    fold_rows = []
    score_parts = []
    for year in DEV["outer_years"]:
        tr, va, w = folds[year]
        fit_at = va.t_signal.min()
        past = ic.loc[dates.reindex(ic.index) < fit_at]
        r_key, f_key = choose(past, RIDGES), choose(past, FORESTS)
        fold_rows.append(
            {
                "year": year,
                "train_rows": len(tr),
                "last_exit": str(tr.t_exit.max().date()),
                "inner_months": len(past),
                "ridge": r_key,
                "forest": f_key,
            }
        )
        s = grid_scores.loc[va.index, KEY + ["EP", "EQ3", r_key, f_key]].rename(
            columns={r_key: "RIDGE3", f_key: "RF3"}
        )
        for j in (1, 2):
            s[f"RIDGE{j}"] = (
                Ridge(alpha=RIDGES[r_key])
                .fit(tr[X[:j]], tr[Y], sample_weight=w)
                .predict(va[X[:j]])
            )
        score_parts.append(s)

    outer_scores = pd.concat(score_parts, ignore_index=True)
    outer_scores.to_parquet(private_out / "scores.parquet", index=False)
    v = outer_scores.merge(p.loc[p.ym >= "202001", KEY + [Y]], on=KEY, validate="1:1")
    ic_outer = rank_ic(v, ["EP", "EQ3", "RIDGE1", "RIDGE2", "RIDGE3", "RF3"])
    sim_dir = private_out / "sim"
    sim_dir.mkdir()
    port_summary = simulate(v, SPEC, sim_dir)
    flows = pd.read_csv(sim_dir / "ideal_monthly.csv", dtype={"ym": str})
    main = flows[(flows.bps == COST) & (flows.assumption == "median")]
    net = main.pivot(index="ym", columns=["score", "policy"], values="ret")

    diffs = {
        "P1": ic_outer["RIDGE3"] - ic_outer["RIDGE1"],
        "P2": ic_outer["RF3"] - ic_outer["RIDGE3"],
        "P3_sim": net[("RF3", "standard")] - net[("RIDGE3", "standard")],
        "P4_sim": net[("RF3", "buffer")] - net[("RF3", "standard")],
    }
    orig_paired = pd.read_csv("output/report/forward/development/paired.csv").set_index("pair")
    compare_rows = []
    for key, s in diffs.items():
        st = paired(s)
        yearly = s.groupby(s.index.str[:4]).mean().to_dict()
        compare_rows.append(
            {
                "pair": key,
                "orig_mean": float(orig_paired.loc[key, "mean"]),
                "sym_mean": float(st["mean"]),
                "delta_sym_minus_orig": float(st["mean"] - orig_paired.loc[key, "mean"]),
                "sym_wins": int(st["wins"]),
                "sym_low": float(st["low"]),
                "sym_high": float(st["high"]),
                **{f"sym_{y}": float(val) for y, val in sorted(yearly.items())},
            }
        )

    # Also summarize single-model IC and 10bp net CAGR
    model_rows = []
    orig_core = pd.read_csv("output/report/forward/development/core_summary.csv")
    orig_std = orig_core[orig_core["mode"] == "standard"].set_index("score")
    sym_std = port_summary[
        (port_summary.policy == "standard")
        & (port_summary.bps == COST)
        & (port_summary.assumption == "median")
    ].set_index("score")
    for score, orig_key in [
        ("EP", "EP"),
        ("EQ3", "EQ3"),
        ("RIDGE3", "R3"),
        ("RF3", "RF3"),
    ]:
        model_rows.append(
            {
                "score": score,
                "orig_ic": float(orig_std.loc[orig_key, "ic"]),
                "sym_ic": float(ic_outer[score].mean()),
                "orig_net_cagr": float(orig_std.loc[orig_key, "net"]),
                "sym_net_cagr": float(sym_std.loc[score, "cagr"]),
                "orig_turnover": float(orig_std.loc[orig_key, "turnover"]),
                "sym_turnover": float(sym_std.loc[score, "monthly_turnover"]),
            }
        )

    pd.DataFrame(fold_rows).to_csv(public_out / "folds.csv", index=False)
    pd.DataFrame(compare_rows).to_csv(public_out / "paired_compare.csv", index=False, float_format="%.12g")
    pd.DataFrame(model_rows).to_csv(public_out / "model_compare.csv", index=False, float_format="%.12g")
    print(f"Wrote symmetric sensitivity tables to {public_out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("private_out", type=Path)
    ap.add_argument("--out", type=Path, default=Path("output/report/study/symmetric"))
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    run(args.private_out, args.out, args.workers)
