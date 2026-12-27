"""Contrast target-list retention with actual holdings after known halts."""

import numpy as np
import pandas as pd

from Code.forward_fit import Y
from Code.settlement import auction, nav, targets
from tools.diagnosis.common import EVAL, ROOT, load
from tools.models.evaluate import MODELS, dump
from tools.models.fit import BASE


def replay(v, book, nodes, actual):
    months = list(v.groupby("ym"))
    dates = pd.Index(sorted(set(v.t_enter) | set(v.t_exit)))
    names = pd.Index(sorted(v.ts_code.unique()))
    assert len(dates) == 37 and dates.equals(pd.Index(sorted(nodes.date.unique())))

    def matrix(col):
        return (
            nodes.pivot(index="date", columns="ts_code", values=col)
            .reindex(index=dates, columns=names)
            .to_numpy()
        )

    stop = matrix("state") == "halt"
    marks = matrix("mark")
    fixed = {
        k: names.get_indexer(g.ts_code)
        for k, g in book.groupby(["score", "policy", "ym"])
    }
    rows = []
    ones = np.ones(len(names))
    for model in MODELS:
        for rule in ["standard", "buffer"]:
            cash = 1.0
            asset = np.zeros(len(names))
            for i, (ym, g) in enumerate(months):
                assert (
                    g.ts_code.is_monotonic_increasing
                    and g.t_enter.eq(dates[i]).all()
                    and g.t_exit.eq(dates[i + 1]).all()
                )
                ids = names.get_indexer(g.ts_code)
                eligible = np.zeros(len(names), bool)
                eligible[ids] = True
                orig = fixed[model, rule, ym]
                assert min(orig) >= 0
                t = (
                    ids[targets(g[model].to_numpy(), asset[ids], rule == "buffer")]
                    if actual
                    else orig
                )
                pre = asset.sum() + cash
                # Marked-value units are reset to 1 at each monthly opening.
                fill = auction(
                    asset, ones, cash, eligible, t, ~stop[i], asset * (~stop[i]), 0.001
                )
                cash = fill.cash
                held = fill.quantity > 0
                stale = held & (stop[i] | stop[i + 1])
                price = np.full(len(names), np.nan)
                price[ids] = 1 + g[Y].to_numpy()
                price[stale] = marks[i + 1, stale] / marks[i, stale]
                end = nav(fill.quantity, price, cash)
                asset = np.where(held, fill.quantity * price, 0)
                rows.append(
                    {
                        "score": model,
                        "policy": rule,
                        "ym": ym,
                        "changes": len(np.setdiff1d(t, orig)),
                        "cash": cash,
                        "nav": end,
                        "ret": end / pre - 1,
                        "turnover": fill.fees / 0.001 / pre,
                        "blocked_buy": fill.blocked_buy,
                        "blocked_sell": fill.blocked_sell,
                        "marked": stale.sum(),
                        "frozen_end": asset[stop[i + 1]].sum() / end,
                    }
                )
    return pd.DataFrame(rows).set_index(["score", "policy", "ym"]).sort_index()


def main():
    dest, _, v = load()
    book = pd.read_parquet(EVAL / "targets.parquet")
    nodes = pd.read_csv(BASE / "results/nodes.csv", parse_dates=["date"])
    old = (
        pd.read_csv(ROOT / "models/halts.csv", dtype={"ym": str})
        .set_index(["score", "policy", "ym"])
        .sort_index()
    )
    base = replay(v, book, nodes, False)
    cols = [
        "ret",
        "nav",
        "cash",
        "turnover",
        "blocked_buy",
        "blocked_sell",
        "marked",
        "frozen_end",
    ]
    assert base.index.equals(old.index)
    np.testing.assert_allclose(base[cols], old[cols], atol=1e-10)
    new = replay(v, book, nodes, True)
    new["delta"] = new.ret - base.ret
    np.testing.assert_allclose(new.xs("standard", level=1).delta, 0, atol=1e-10)
    dump(new.reset_index(), dest, "execution")
    print(
        new.groupby(level=[0, 1])[
            ["changes", "blocked_buy", "blocked_sell", "delta"]
        ].sum()
    )
    for d in (base, new):
        r = d.ret.unstack([0, 1])
        print(
            "P3, P4 in bp",
            10000 * (r["RF3", "standard"] - r["RIDGE3", "standard"]).mean(),
            10000 * (r["RF3", "buffer"] - r["RF3", "standard"]).mean(),
        )


if __name__ == "__main__":
    main()
