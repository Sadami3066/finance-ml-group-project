"""Locked-parameter feature comparisons on the corrected development universe."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from Code.forward_fit import KEY, RIDGES, X, Y, fold, forest
from Code.panel import base
from tools.models.fit import BASE, GRIDS, panel, query_labels

SIZE = ["size", "float_share"]
PRICE = ["reversal", "volatility"]
SETS = {"B": X, "S": X + SIZE, "P": X + PRICE, "SP": X + SIZE + PRICE}
MODELS = ["RIDGE3", "RF3", "GB", "LAMBDA"]


def price_features(d, p):
    r = d.pivot(index="ym", columns="ts_code", values=Y)
    months = pd.period_range("2015-01", "2022-12", freq="M").strftime("%Y%m")
    r = r.reindex(months)
    dates = d.groupby("ym").t_exit.max().reindex(months).shift(2)
    if not (p.ym.map(dates) < p.t_signal).all():
        raise ValueError("Unsettled return")
    i, j = r.index.get_indexer(p.ym), r.columns.get_indexer(p.ts_code)
    if (i < 12).any() or (j < 0).any():
        raise ValueError("Missing history")
    past = r.to_numpy()[i[:, None] - np.arange(2, 13), j[:, None]]
    if not np.isfinite(past).all():
        raise ValueError("Incomplete window")
    np.testing.assert_allclose(
        (1 + past).prod(axis=1) - 1, p.mom_open, atol=1e-12, rtol=0
    )
    return -past[:, 0], past.std(axis=1, ddof=1)


def features():
    p = panel(BASE)
    p["size"] = np.log(p.total_mv)
    p["float_share"] = p.circ_mv / p.total_mv
    p["reversal"], p["volatility"] = price_features(base(), p)
    for col in SIZE + PRICE:
        g = p.groupby("ym")[col]
        x = p[col].clip(
            g.transform("quantile", q=0.01), g.transform("quantile", q=0.99)
        )
        group = x.groupby(p.ym)
        p[col] = (x - group.transform("mean")) / group.transform("std", ddof=0)
    if not np.isfinite(p[SETS["SP"]]).all(axis=None):
        raise ValueError("Invalid cross section")
    return p


def predict(tr, va, w, cols, model, setting):
    if model == "RIDGE3":
        return (
            Ridge(alpha=RIDGES[setting])
            .fit(tr[cols], tr[Y], sample_weight=w)
            .predict(va[cols])
        )
    if model == "RF3":
        return forest(setting, tr, va, w, cols)[0]
    import lightgbm as lgb

    if lgb.__version__ != "4.6.0":
        raise ValueError("LightGBM version")
    rank = model == "LAMBDA"
    leaves, size = GRIDS[model][setting]
    opts = {
        "objective": "lambdarank" if rank else "regression",
        "learning_rate": 0.05,
        "seed": 42,
        "num_threads": 2,
        "deterministic": True,
        "force_col_wise": True,
        "verbosity": -1,
        "metric": "None",
        "num_leaves": -leaves,
        "min_data_in_leaf": size,
    }
    if rank:
        opts.update(
            lambdarank_truncation_level=30,
            lambdarank_norm=True,
            label_gain=[0, 1, 3, 7, 15],
        )
    groups, levels = query_labels(tr)
    data = lgb.Dataset(
        tr[cols].to_numpy(),
        label=levels if rank else tr[Y].to_numpy(),
        weight=(w * len(tr)).to_numpy(),
        group=groups if rank else None,
    )
    booster = lgb.train(opts, data, num_boost_round=150)
    if booster.num_trees() != 150:
        raise ValueError("Unexpected tree count")
    return booster.predict(va[cols].to_numpy(), num_threads=2)


ABLATIONS = {
    "SP": SETS["SP"],
    **{col: [x for x in SETS["SP"] if x != col] for col in SETS["SP"]},
}


def run(out, *, sets=SETS):
    if not out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private directory required")
    out.mkdir(parents=True)
    p = features()
    settings = pd.read_csv("output/report/models/folds.csv").set_index(
        ["year", "model"]
    )

    def one(year):
        tr, va, w = fold(p, year)
        result = va[KEY].copy()
        for model in MODELS:
            row = settings.loc[year, model]
            if (
                pd.Timestamp(row.last_inner_exit) >= va.t_signal.min()
                or pd.Timestamp(row.last_train_exit) != tr.t_exit.max()
            ):
                raise ValueError("Wrong setting date")

            def fit(key, model=model, setting=row.setting):
                return predict(tr, va, w, sets[key], model, setting)

            with ThreadPoolExecutor(4) as pool:
                for key, values in zip(sets, pool.map(fit, sets), strict=True):
                    if not np.isfinite(values).all():
                        raise ValueError("Nonfinite scores")
                    result[f"{model}_{key}"] = values
            print(year, model, flush=True)
        result.to_parquet(out / f"{year}.parquet", index=False)

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, range(2020, 2023)))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--ablation", action="store_true")
    args = parser.parse_args()
    run(args.out, sets=ABLATIONS if args.ablation else SETS)
