"""Produce out-of-year candidate scores. No access to formal test files."""

import argparse
import hashlib
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from .models import X, Y, rank_ic

KEY = ["ym", "ts_code"]
DATES = ["t_signal", "t_exit"]
DEV = yaml.safe_load(Path("configs/development.yaml").read_text(encoding="utf-8"))
SPEC = yaml.safe_load(Path("configs/research_spec.yaml").read_text(encoding="utf-8"))
MODELS = SPEC["models"]
RF = MODELS["random_forest"]
RIDGES = {f"ridge_{a}": a for a in MODELS["ridge"]["lambda_grid"]}
FORESTS = {
    f"rf_{d}_{n}": (-d, n)
    for d, n in product(RF["max_depth_grid"], RF["min_samples_leaf_grid"])
}
TOL = MODELS["selection_tie_tolerance"]


def source():
    src = Path("runs/baseline/features.parquet")
    if hashlib.sha256(src.read_bytes()).hexdigest() != DEV["input_sha256"]:
        raise ValueError("Unexpected feature snapshot")
    p = pd.read_parquet(src)
    if (
        p.ym.max() != "202212"
        or p.duplicated(KEY).any()
        or not (p.t_exit > p.t_signal).all()
    ):
        raise ValueError("Invalid development calendar or keys")
    return p


def fold(p, year):
    va = p[p.ym.str.startswith(str(year))]
    at = va.t_signal.min()
    tr = p[(p.t_exit < at) & (p.t_signal < at) & p[Y].notna()]
    if year > 2022 or tr.ym.nunique() < DEV["min_train"] or va.ym.nunique() != 12:
        raise ValueError("Invalid fold")
    w = 1 / (tr.ym.nunique() * tr.groupby("ym").ym.transform("size"))
    return tr, va, w


def forest(key, tr, va, w, columns):
    d, n = FORESTS[key]
    opts = {
        k: v
        for k, v in RF.items()
        if not k.endswith("_grid") and k not in ("tie_break", "max_samples")
    }
    draws = int(RF["max_samples"] * len(tr))
    model = RandomForestRegressor(
        max_depth=-d, min_samples_leaf=n, max_samples=draws, **opts
    )
    model.fit(tr[columns], tr[Y], sample_weight=w)
    if any(t.tree_.weighted_n_node_samples[0] != draws for t in model.estimators_):
        raise ValueError("Bootstrap draw count")
    return model.predict(va[columns]), model


def choose(history, grid):
    if (
        len(history) < DEV["min_inner"]
        or not np.isfinite(history[list(grid)]).all().all()
    ):
        raise ValueError("Insufficient paired months")
    m = history[list(grid)].mean()
    return max(m[m >= m.max() - TOL].index, key=grid.get)


def estimate(p, out, workers, *, first_changed_month=None):
    dest = out / "base"
    dest.mkdir()
    folds = {y: fold(p, y) for y in range(DEV["inner_start"], 2023)}
    grid = [*RIDGES, *FORESTS]
    grid_scores = p.loc[p.ym >= str(DEV["inner_start"]) + "01", KEY].copy()
    audit = []
    for year, (tr, va, w) in folds.items():
        audit.append(
            {
                "year": year,
                "fit": va.t_signal.min(),
                "train_months": tr.ym.nunique(),
                "rows": len(tr),
                "first": tr.ym.min(),
                "last": tr.ym.max(),
                "last_exit": tr.t_exit.max(),
                "draws": int(RF["max_samples"] * len(tr)),
            }
        )
        for k, a in RIDGES.items():
            m = Ridge(alpha=a).fit(tr[X], tr[Y], sample_weight=w)
            grid_scores.loc[va.index, k] = m.predict(va[X])

    def predict(pair):
        year, k = pair
        tr, va, w = folds[year]
        pred, model = forest(k, tr, va, w, X)
        train_ic = None
        if year in DEV["outer_years"]:
            train_ic = rank_ic(
                tr.assign(fitted=model.predict(tr[X])), ["fitted"]
            ).fitted.mean()
        return year, k, pred, train_ic

    train = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for year, k, pred, train_ic in pool.map(predict, product(folds, FORESTS)):
            grid_scores.loc[folds[year][1].index, k] = pred
            train[year, k] = train_ic
            print(year, k, flush=True)
    if not np.isfinite(grid_scores[grid]).all().all():
        raise ValueError("Missing scores")
    grid_scores["EP"] = p.z_ep
    grid_scores["EQ3"] = p[X].mean(axis=1)
    grid_scores.to_parquet(dest / "grid.parquet", index=False)
    pilot = pd.read_parquet("runs/baseline/candidates.parquet").set_index(KEY)
    # A documented vintage correction can change all subsequent fits. The
    # unchanged prefix must still reproduce every original candidate score.
    if first_changed_month is not None:
        pilot = pilot[pilot.index.get_level_values("ym") < first_changed_month]
        if pilot.empty:
            raise ValueError("Missing historical comparison period")
    np.testing.assert_allclose(
        grid_scores.set_index(KEY).loc[pilot.index, grid],
        pilot[grid],
        rtol=0,
        atol=1e-12,
    )
    ic = rank_ic(grid_scores.assign(**{Y: p[Y]}), grid + ["EP", "EQ3"])
    ic.to_csv(dest / "inner.csv")
    dates = p.groupby("ym").t_exit.max()
    scores = []
    for item in audit:
        year = item["year"]
        if year not in DEV["outer_years"]:
            continue
        tr, va, w = folds[year]
        past = ic.loc[dates.reindex(ic.index) < item["fit"]]
        r, f = choose(past, RIDGES), choose(past, FORESTS)
        item.update(
            inner=len(past),
            inner_last=past.index.max(),
            inner_exit=dates[past.index].max(),
            ridge=r,
            forest=f,
            train_rf=train[year, f],
            inner_rf=past[f].mean(),
            inner_ep=past.EP.mean(),
        )
        s = grid_scores.loc[va.index, KEY + ["EP", "EQ3", r, f]].rename(
            columns={r: "RIDGE3", f: "RF3"}
        )
        for j in (1, 2):
            s["RIDGE" + str(j)] = (
                Ridge(alpha=RIDGES[r])
                .fit(tr[X[:j]], tr[Y], sample_weight=w)
                .predict(va[X[:j]])
            )
        scores.append(s)
    pd.DataFrame(audit).to_csv(dest / "folds.csv", index=False)
    pd.concat(scores).to_parquet(dest / "scores.parquet", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    out = Path("runs") / args.run
    if not args.run.isascii() or not args.run.isalnum():
        raise ValueError("Use a new run name")
    p = source()
    out.mkdir()
    with threadpool_limits(limits=1):
        estimate(p, out, args.workers)
