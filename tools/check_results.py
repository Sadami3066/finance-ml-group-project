"""Recalculate the published summaries without loading any stock-level data."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd


def check(folder):
    if not __debug__:
        raise RuntimeError("Enable assertions")

    def read(name):
        return pd.read_csv(folder / (name + ".csv"))

    def same(x, y):
        np.testing.assert_allclose(x, y, atol=1e-10, rtol=1e-10)

    data = read("monthly_ic")
    params = read("folds")
    candidates = read("candidate_ic")
    pf = read("portfolios")
    assert len(params) == 5 and len(data) == 36 and len(pf) == 135
    assert (params.last_exit < params.fit).all()
    assert not pf.duplicated(["score", "policy", "bps", "assumption"]).any()
    assert params.year.tolist() == list(range(2018, 2023))
    g = data
    assert g.ym.tolist() == [
        y * 100 + m for y in range(2020, 2023) for m in range(1, 13)
    ]
    cand = candidates.set_index("ym")
    assert len(cand) == 60 and cand.index.is_unique
    for f in params[params.year >= 2020].itertuples():
        assert f.inner_exit < f.fit and f.inner_last == (f.year - 1) * 100 + 11
        hist = cand.loc[: int(f.inner_last)]
        assert len(hist) == f.inner
        means = hist.mean()
        for family, winner in [("rf_", f.forest), ("ridge_", f.ridge)]:
            m = means[means.index.str.startswith(family)]
            assert len(m) == 6 and m.notna().all()

            def preference(key):
                items = key.split("_")
                if len(items) == 3:
                    return -int(items[1]), int(items[2])
                return float(items[1]), 0

            assert max(m[m >= m.max() - 0.0001].index, key=preference) == winner
        same(means[f.forest], f.inner_rf)
        outer = g[g.ym // 100 == f.year]
        same(cand.loc[outer.ym, f.forest], outer.RF3)
        same(cand.loc[outer.ym, f.ridge], outer.RIDGE3)
    flows = read("trades_base")
    assert (
        len(flows) == 324
        and (flows.bps == 10).all()
        and (flows.assumption == "median").all()
    )
    same(flows.buys + flows.sells, flows.turnover)
    same(flows.cost, flows.turnover * 0.001)
    for (model, policy), path in flows.groupby(["score", "policy"]):
        same((1 + path.ret).cumprod(), path.nav)
        results = pf[
            (pf.score == model)
            & (pf.policy == policy)
            & (pf.bps == 10)
            & (pf.assumption == "median")
        ]
        same(path.nav.iloc[-1] ** (1 / 3) - 1, results.cagr.item())
        same(path.turnover.mean(), results.monthly_turnover.item())

    net = flows.pivot(index="ym", columns=["score", "policy"], values="ret")
    pairs = read("paired").set_index("pair")
    assert pairs.index.tolist() == ["P1", "P2", "P3", "P4"]
    assert net.index.tolist() == g.ym.tolist()
    diffs = [
        g.RIDGE3 - g.RIDGE1,
        g.RF3 - g.RIDGE3,
        net["RF3", "standard"] - net["RIDGE3", "standard"],
        net["RF3", "buffer"] - net["RF3", "standard"],
    ]
    for row, diff in zip(pairs.itertuples(), diffs, strict=True):
        assert diff.notna().all()
        same(row.mean, diff.mean())
        assert row.wins == (diff > 0).sum()
    print(
        "OK: 36 months, 3 annual parameter selections, P1-P4, 135 portfolio summaries, 9 primary paths."
    )


if __name__ == "__main__":
    check(
        Path(
            sys.argv[1]
            if len(sys.argv) > 1
            else Path(__file__).resolve().parents[1] / "output/tables"
        )
    )
