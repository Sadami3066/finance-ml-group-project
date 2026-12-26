"""Verify the corrected baseline, then save rolling predictions without evaluating them."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from Code.forward_fit import (
    DEV,
    FORESTS,
    KEY,
    RIDGES,
    X,
    Y,
    choose,
    fold,
    rank_ic,
    source,
)
from tools.provenance.refit import repair

BASE = Path(".private/provenance")
PARAMS = list(product([7, 15, 31], [100, 500]))
GRIDS = {"RIDGE3": RIDGES, "RF3": FORESTS}
for family in ["GB", "LAMBDA"]:
    GRIDS[family] = {
        f"{family}_{leaves}_{size}": (-leaves, size) for leaves, size in PARAMS
    }


def panel(root):
    d = pd.read_parquet(root / "results/features.parquet")
    pd.testing.assert_frame_equal(d, repair(source()), check_exact=True)
    v = d[d.ym >= "202001"]
    sm = pd.read_csv("output/sample.csv", dtype={"ym": str}).set_index("ym")
    if not sm.pool.equals(v.groupby("ym").size()) or not sm.observed.equals(
        v.groupby("ym")[Y].count()
    ):
        raise ValueError("D05 changed")
    if not pd.MultiIndex.from_frame(d[KEY]).is_monotonic_increasing:
        raise ValueError("Unordered stock-month keys")
    return d


def query_labels(tr):
    if (
        tr.duplicated(KEY).any()
        or not pd.MultiIndex.from_frame(tr[KEY]).is_monotonic_increasing
    ):
        raise ValueError("Sort by month and code before forming queries")
    if not np.isfinite(tr[Y]).all():
        raise ValueError("Unobserved label in training")
    by_month = tr.groupby("ym", sort=False)[Y]
    groups = by_month.size()
    if not np.array_equal(
        np.repeat(groups.index.to_numpy(), groups.to_numpy()), tr.ym.to_numpy()
    ):
        raise ValueError("Query boundaries")
    # Integer arithmetic on doubled average ranks avoids rounding at quintile cuts.
    rank2 = (2 * by_month.rank(method="average")).astype(int)
    levels = (5 * rank2 - 1) // (2 * by_month.transform("size"))
    return groups.to_numpy(), levels.to_numpy()


def past_ic(ic, p, at):
    exits = p.groupby("ym").t_exit.max().reindex(ic.index)
    if exits.isna().any() or not ic.index.is_unique:
        raise ValueError("Missing exit or duplicate month")
    return ic.loc[exits < at]


def verify_base(p, root):
    b = root / "refit/base"
    old = pd.read_parquet(b / "grid.parquet")
    history = p[p.ym >= "201801"]
    if not old[KEY].equals(history[KEY].reset_index(drop=True)):
        raise ValueError("Candidate keys")
    old.index = history.index
    grid = [*RIDGES, *FORESTS, "EP", "EQ3"]
    ic = rank_ic(old.assign(**{Y: history[Y]}), grid)
    ref = pd.read_csv(b / "inner.csv", dtype={"ym": str}).set_index("ym")
    pd.testing.assert_frame_equal(ic, ref, atol=1e-12, rtol=0)
    outer = pd.read_parquet(b / "scores.parquet")
    annual = pd.read_csv(b / "folds.csv").set_index("year")
    if not outer[KEY].equals(p.loc[p.ym >= "202001", KEY].reset_index(drop=True)):
        raise ValueError("Outer keys")
    outer.index = p.index[p.ym >= "202001"]
    rows = []
    for year in DEV["outer_years"]:
        tr, va, w = fold(p, year)
        at = va.t_signal.min()
        past = past_ic(ic, p, at)
        record = annual.loc[year]
        ridge = choose(past, RIDGES)
        forest = choose(past, FORESTS)
        if (ridge, forest, len(past), len(tr), tr.t_exit.max()) != (
            record.ridge,
            record.forest,
            record.inner,
            record.rows,
            pd.Timestamp(record.last_exit),
        ):
            raise ValueError("Re-selection mismatch")
        for col, name in [
            ("RIDGE3", ridge),
            ("RF3", forest),
            ("EP", "EP"),
            ("EQ3", "EQ3"),
        ]:
            np.testing.assert_array_equal(
                outer.loc[va.index, col], old.loc[va.index, name]
            )
        m = Ridge(alpha=RIDGES[ridge]).fit(tr[X], tr[Y], sample_weight=w)
        np.testing.assert_allclose(
            m.predict(va[X]), outer.loc[va.index, "RIDGE3"], atol=1e-12, rtol=0
        )
        training = rank_ic(
            tr.assign(RIDGE3=m.predict(tr[X]), EP=tr.z_ep, EQ3=tr[X].mean(axis=1)),
            ["RIDGE3", "EP", "EQ3"],
        ).mean()
        rows.append({"year": year, **training.to_dict(), "RF3": record.train_rf})
        print(year, ridge, forest, len(past), tr.t_exit.max(), flush=True)
    return pd.DataFrame(rows).set_index("year")


def fit_grid(p, model, out):
    import lightgbm as lgb

    if lgb.__version__ != "4.6.0":
        raise ValueError("Unexpected LightGBM version")
    ranking = model == "LAMBDA"
    settings = {
        "boosting_type": "gbdt",
        "objective": "lambdarank" if ranking else "regression",
        "learning_rate": 0.05,
        "seed": 42,
        "num_threads": 2,
        "deterministic": True,
        "force_col_wise": True,
        "verbosity": -1,
        "metric": "None",
    }
    if ranking:
        settings.update(
            lambdarank_truncation_level=30,
            lambdarank_norm=True,
            label_gain=[0, 1, 3, 7, 15],
        )
    frames = []
    train = []
    for year in range(2018, 2023):
        tr, va, w = fold(p, year)
        weights = (w * len(tr)).to_numpy()
        groups, levels = query_labels(tr)
        np.testing.assert_allclose(
            np.add.reduceat(weights, np.cumsum(groups) - groups), len(tr) / len(groups)
        )
        xt, xv = tr[X].to_numpy(), va[X].to_numpy()
        label = levels if ranking else tr[Y].to_numpy()

        def fit(name, xt=xt, xv=xv, label=label, groups=groups, weights=weights):
            neg_leaves, size = GRIDS[model][name]
            data = lgb.Dataset(
                xt, label=label, weight=weights, group=groups if ranking else None
            )
            booster = lgb.train(
                dict(settings, num_leaves=-neg_leaves, min_data_in_leaf=size),
                data,
                num_boost_round=150,
            )
            if booster.num_trees() != 150:
                raise ValueError("Unexpected tree count")
            return (
                name,
                booster.predict(xv, num_threads=2),
                booster.predict(xt, num_threads=2),
            )

        predictions = va[KEY].copy()
        insample = tr[["ym", Y]].copy()
        with ThreadPoolExecutor(max_workers=3) as pool:
            for name, test, training in pool.map(fit, GRIDS[model]):
                predictions[name] = test
                insample[name] = training
        if not np.isfinite(predictions[list(GRIDS[model])]).all(axis=None):
            raise ValueError("Non-finite predictions")
        frames.append(predictions)
        train.append(rank_ic(insample, list(GRIDS[model])).mean().rename(year))
        print(model, year, len(tr), len(va), flush=True)
    pd.concat(frames).to_parquet(out / (model + ".parquet"))
    pd.DataFrame(train).rename_axis("year").to_csv(out / (model + "_training.csv"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--root", type=Path, default=BASE)
    args = parser.parse_args()
    if not args.out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private output only")
    args.out.mkdir(parents=True)
    p = panel(args.root)
    verify_base(p, args.root).to_csv(args.out / "baseline_training.csv")
    for model in ("GB", "LAMBDA"):
        fit_grid(p, model, args.out)


if __name__ == "__main__":
    main()
