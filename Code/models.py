"""Time-ordered validation only. No path in this module fits the held-out period."""

import json
from concurrent.futures import ThreadPoolExecutor
from itertools import product

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from .panel import Y

X = ["z_ep", "z_roe", "z_mom"]
MAIN = ["EP", "EQ3", "RIDGE3", "RF3"]
SCORES = ["EP", "EQ3", "RIDGE1", "RIDGE2", "RIDGE3", "RF3"]
YEARS = ("2020", "2021", "2022")


def split(p, year):
    val = p[p.ym.str.startswith(year)]
    at = val.t_signal.min()
    tr = p[(p.t_signal < at) & (p.t_exit < at) & p[Y].notna()]
    if len(tr) == 0 or val.ym.nunique() != 12 or year not in YEARS:
        raise ValueError("Invalid development fold")
    weights = 1 / (tr.ym.nunique() * tr.groupby("ym").ym.transform("size"))
    return tr, val, weights


def rank_ic(frame, cols):
    # Exclude missing labels only when evaluating. Average ranks handle ties.
    v = frame.dropna(subset=[Y])
    ranks = v.groupby("ym")[[*cols, Y]].rank(method="average")
    r = ranks - ranks.groupby(v.ym).transform("mean")
    ss = r.pow(2).groupby(v.ym).sum()
    cross = r[cols].mul(r[Y], axis=0).groupby(v.ym).sum()
    return cross / np.sqrt(ss[cols].mul(ss[Y], axis=0)).replace(0, np.nan)


def choose(ic, keys, tie):
    m = ic[list(keys)].dropna(axis=1).mean()
    if m.empty or len(ic) != 36:
        raise ValueError("No complete validation grid")
    return max(m[m >= m.max() - tie].index, key=keys.get)


def fit(p, cfg, out, workers):
    if p.ym.max() > "202212":
        raise ValueError("Held-out months are locked")
    v = p[p.split.eq("validation")].copy()
    v["EP"] = v.z_ep
    v["EQ3"] = v[X].mean(axis=1)
    cand = v[["ym", "ts_code", Y]].copy()
    ridge = {f"ridge_{a}": a for a in cfg["ridge"]["lambda_grid"]}
    rf = cfg["random_forest"]
    forests = {
        f"rf_{d}_{n}": (-d, n)
        for d, n in product(rf["max_depth_grid"], rf["min_samples_leaf_grid"])
    }
    fixed = {
        k: v for k, v in rf.items() if not k.endswith("_grid") and k != "tie_break"
    }
    fraction = fixed.pop("max_samples")
    folds = {year: split(p, year) for year in YEARS}
    manifest = {}
    for year, (tr, va, w) in folds.items():
        manifest[year] = {
            "signal": str(va.t_signal.min().date()),
            "n": len(tr),
            "first": tr.ym.min(),
            "last": tr.ym.max(),
            "weight_sum": float(w.sum()),
            "last_exit": str(tr.t_exit.max().date()),
            "draws": int(fraction * len(tr)),
        }
        v.loc[va.index, "HISTMEAN"] = np.average(tr[Y], weights=w)
        for key, a in ridge.items():
            model = Ridge(alpha=a).fit(tr[X], tr[Y], sample_weight=w)
            cand.loc[va.index, key] = model.predict(va[X])

    def forest(task):
        year, key = task
        tr, va, w = folds[year]
        neg_d, n = forests[key]
        # Fractional max_samples is relative to the SUM of sample weights
        # in this sklearn build. Keep month probabilities but specify the count.
        count = manifest[year]["draws"]
        model = RandomForestRegressor(
            max_samples=count, max_depth=-neg_d, min_samples_leaf=n, **fixed
        )
        model.fit(tr[X], tr[Y], sample_weight=w)
        if any(
            tree.tree_.weighted_n_node_samples[0] != count for tree in model.estimators_
        ):
            raise ValueError("Wrong bootstrap draw count")
        return va.index, key, model.predict(va[X])

    with threadpool_limits(limits=1), ThreadPoolExecutor(max_workers=workers) as pool:
        for i, (idx, key, pred) in enumerate(
            pool.map(forest, product(YEARS, forests)), 1
        ):
            cand.loc[idx, key] = pred
            print("forest", i, "/ 18", key, flush=True)
    keys = [*ridge, *forests]
    if not np.isfinite(cand[keys]).all().all():
        raise ValueError("Missing predictions")
    ic = rank_ic(cand, keys)
    tol = cfg["selection_tie_tolerance"]
    rk = choose(ic, ridge, tol)
    fk = choose(ic, forests, tol)
    v["RIDGE3"], v["RF3"] = cand[rk], cand[fk]
    for year, (tr, va, w) in folds.items():
        for n in [1, 2]:
            model = Ridge(alpha=ridge[rk]).fit(tr[X[:n]], tr[Y], sample_weight=w)
            v.loc[va.index, "RIDGE" + str(n)] = model.predict(va[X[:n]])
    cand.to_parquet(out / "candidates.parquet", index=False)
    ic.to_csv(out / "candidate_rank_ic.csv")
    (out / "selection.json").write_text(
        json.dumps({"folds": manifest, "ridge": rk, "rf": fk}, indent=2),
        encoding="utf-8",
    )
    v.to_parquet(out / "scores.parquet", index=False)
    return v
