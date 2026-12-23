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
    assert len(params) == 20 and len(data) == 144 and len(pf) == 540
    assert (params.last_exit < params.fit).all()
    assert not pf.duplicated(["scenario", "score", "policy", "bps", "assumption"]).any()
    for k, g in data.groupby("scenario"):
        assert g.ym.tolist() == [
            y * 100 + m for y in range(2020, 2023) for m in range(1, 13)
        ]
        assert (g.prior_end < g.ym).all()
        cand = candidates[candidates.scenario == k].set_index("ym")
        assert len(cand) == 60 and cand.index.is_unique
        for f in params[(params.year >= 2020) & (params.scenario == k)].itertuples():
            assert f.inner_exit < f.fit and f.inner_last == (f.year - 1) * 100 + 11
            hist = cand.loc[: int(f.inner_last)]
            assert len(hist) == f.inner
            means = hist.drop(columns="scenario").mean()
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
        flows = read("trades_" + k)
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
                (pf.scenario == k)
                & (pf.score == model)
                & (pf.policy == policy)
                & (pf.bps == 10)
                & (pf.assumption == "median")
            ]
            same(path.nav.iloc[-1] ** (1 / 3) - 1, results.cagr.item())
            same(path.turnover.mean(), results.monthly_turnover.item())
    for a, b in [("matched", "stale"), ("base", "short")]:
        same(
            data[data.scenario == a][["size", "count"]],
            data[data.scenario == b][["size", "count"]],
        )
    decisions = read("decisions")
    paths = read("choices")
    assert len(paths) == 144 and len(decisions) == 3
    for item in decisions.itertuples():
        assert item.by_ic == ("RF3" if item.rf_ic - item.ep_ic > 0.0001 else "EP")
        assert item.by_net == ("RF3" if item.rf_net > item.ep_net else "EP")
        view = paths[paths.ym // 100 == item.year]
        for rule in ["by_ic", "by_net"]:
            same(view[view.rule == rule].ic, view[view.rule == getattr(item, rule)].ic)
    print(
        "OK: 4 panels, 12 nested selections, 540 portfolio summaries, 36 primary paths, 3 decisions per rule."
    )


if __name__ == "__main__":
    check(
        Path(sys.argv[1] if len(sys.argv) > 1 else "output/report/v2/runs/dev2eval01")
    )
