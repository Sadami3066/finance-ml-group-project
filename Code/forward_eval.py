"""Evaluate the four registered comparisons on the shared development panel."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .forward_fit import DEV, KEY, SPEC, Y, source
from .models import SCORES, rank_ic
from .portfolio import rebalance, select, simulate

COST = SPEC["costs"]["primary_cost_bps"]


def replay(frame, score):
    """Ordinary holdings. Check the ordinary portfolio paths against the full simulator."""
    ids = pd.Index(sorted(frame.ts_code.unique()))
    assets, cash = np.zeros(len(ids)), 1.0
    series = []
    for ym, g in frame.groupby("ym"):
        ranked = g.sort_values([score, "ts_code"], ascending=[False, True])
        kept = select(
            ranked.ts_code.tolist(),
            set(),
            False,
            SPEC["portfolio"]["selection_fraction"],
        )
        idx = ids.get_indexer(kept)
        pre = assets.sum() + cash
        pos, cash, buy, sell = rebalance(assets, cash, idx, COST / 10000)
        r = ranked.set_index("ts_code").loc[kept, Y].fillna(g[Y].median()).to_numpy()
        assets = pos
        assets[idx] *= 1 + r
        end = assets.sum() + cash
        series.append(
            {
                "ym": ym,
                "ret": end / pre - 1,
                "turnover": (buy.sum() + sell.sum()) / pre,
                "nav": end,
            }
        )
    return pd.DataFrame(series).set_index("ym")


def paired(s):
    x = s.to_numpy()
    if len(x) != 36 or not np.isfinite(x).all():
        raise ValueError("Incomplete outer comparison")
    rng = np.random.default_rng(DEV["seed"])
    k = DEV["block_length"]
    starts = rng.integers(0, len(x) - k + 1, (DEV["draws"], int(np.ceil(len(x) / k))))
    ix = (starts[:, :, None] + np.arange(k)).reshape(len(starts), -1)[:, : len(x)]
    lo, hi = np.quantile(x[ix].mean(axis=1), [0.025, 0.975])
    return {
        "mean": x.mean(),
        "wins": (x > 0).sum(),
        "tied": (x == 0).sum(),
        "without_best": (x.sum() - x.max()) / (len(x) - 1),
        "low": lo,
        "high": hi,
    }


def export(df, out, name):
    df.to_csv(out / (name + ".csv"), index=False, float_format="%.12g")


def evaluate(inp, out):
    src = inp / "base"
    shared = out / "aggregate"
    shared.mkdir(parents=True)
    p = source()
    outer = p.loc[p.ym >= "202001", KEY + [Y]].reset_index(drop=True)
    scores = pd.read_parquet(src / "scores.parquet", columns=KEY + SCORES)
    if (
        not outer[KEY].equals(scores[KEY])
        or not np.isfinite(scores[SCORES]).all().all()
    ):
        raise ValueError("Unpaired sample or invalid predictions")
    v = scores.merge(outer, on=KEY, validate="1:1")
    ic = rank_ic(v, SCORES)
    monthly = ic.join(v.groupby("ym")[Y].agg(["size", "count"]))
    sub = out / "base"
    sub.mkdir()
    summary = simulate(v, SPEC, sub)
    flows = pd.read_csv(sub / "ideal_monthly.csv", dtype={"ym": str})
    main = flows[(flows.bps == COST) & (flows.assumption == "median")]
    net = main.pivot(index="ym", columns=["score", "policy"], values="ret")
    for score in ["EP", "RF3", "RIDGE3"]:
        np.testing.assert_allclose(
            replay(v, score).ret, net[score, "standard"], rtol=0, atol=1e-12
        )
    contrasts = []
    for name, test in SPEC["statistics"]["primary_comparisons"].items():
        if test["metric"] == "rank_ic":
            diff = ic[test["left"]] - ic[test["right"]]
        elif test["metric"] == "monthly_net_return" and test["cost_bps"] == COST:
            diff = (
                net[tuple(test["left"].split("."))]
                - net[tuple(test["right"].split("."))]
            )
        else:
            raise ValueError("Unknown primary contrast")
        contrasts.append({"pair": name, **paired(diff)})
    export(pd.DataFrame(contrasts), shared, "paired")
    export(main, shared, "trades_base")
    export(monthly.reset_index(), shared, "monthly_ic")
    export(summary, shared, "portfolios")
    export(pd.read_csv(src / "folds.csv"), shared, "folds")
    export(pd.read_csv(src / "inner.csv"), shared, "candidate_ic")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fit")
    parser.add_argument("run")
    args = parser.parse_args()
    if any(not name.isascii() or not name.isalnum() for name in (args.fit, args.run)):
        raise ValueError("Use run names")
    evaluate(Path("runs") / args.fit, Path("runs") / args.run)
