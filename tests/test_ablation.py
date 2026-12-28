from pathlib import Path

import numpy as np
import pandas as pd

from tools.study.cross import ABLATIONS, MODELS, SETS

ROOT = Path("output/report/ablation")


def read(name):
    return pd.read_csv(ROOT / f"{name}.csv", dtype={"ym": str})


def test_single_removals():
    full = SETS["SP"]
    assert len(set(full)) == 7
    assert set(ABLATIONS) == {"SP", *full}
    for col in full:
        assert ABLATIONS[col] == [feature for feature in full if feature != col]


def test_effects_from_months():
    monthly = read("monthly")
    effects = read("effects").set_index(["model", "omitted", "metric"])
    assert len(effects) == 56 and len(monthly) == 36 * 32
    for model in MODELS:
        for field in ("ic", "ret"):
            a = monthly[monthly.model == model].pivot(
                index="ym", columns="omitted", values=field
            )
            assert (
                a.index.tolist()
                == pd.period_range("2020-01", "2022-12", freq="M")
                .strftime("%Y%m")
                .tolist()
            )
            for feature in SETS["SP"]:
                d = a.SP - a[feature]
                row = effects.loc[model, feature, field]
                np.testing.assert_allclose(
                    [
                        d.mean(),
                        d.iloc[:24].mean(),
                        *d.to_numpy().reshape(3, 12).mean(axis=1),
                    ],
                    row[["mean", "before2022", "2020", "2021", "2022"]],
                    atol=1e-10,
                    rtol=0,
                )


def test_portfolios_match_costs_and_pairs():
    costs = (
        read("costs")
        .query("assumption=='median'")
        .set_index(["score", "policy", "bps"])
    )
    pairs = read("comparisons").set_index(["mode", "score", "comparison"])
    assert len(costs) == 50 and len(pairs) == 26
    buffer = read("buffer")
    trades = read("trades")
    np.testing.assert_allclose(
        buffer.gross_delta + buffer.saved_drag, buffer.net_delta, atol=1e-10
    )
    for mode, frame in [("ideal", trades), ("halt", read("halts"))]:
        r = frame.pivot(index="ym", columns=["score", "policy"], values="ret")
        assert r.shape == (36, 10)
        for s in ["EP"] + [m + "_SP" for m in MODELS]:
            diff = r[s, "buffer"] - r[s, "standard"]
            np.testing.assert_allclose(
                diff.mean(), pairs.loc[(mode, s, "buffer-standard"), "mean"], atol=1e-10
            )
            if mode == "ideal":
                part = buffer[buffer.score == s].set_index("ym")
                np.testing.assert_allclose(
                    diff, part.loc[diff.index, "net_delta"], atol=1e-10
                )
                for policy in ("standard", "buffer"):
                    np.testing.assert_allclose(
                        (1 + r[s, policy]).prod() ** (1 / 3) - 1,
                        costs.loc[(s, policy, 10), "cagr"],
                        atol=1e-10,
                    )
                    if s != "EP":
                        np.testing.assert_allclose(
                            (r[s, policy] - r["EP", policy]).mean(),
                            pairs.loc[(mode, s, policy + "-EP"), "mean"],
                            atol=1e-10,
                        )


def test_size_and_market_reconciliation():
    s = read("size_monthly")
    assert len(s) == 720
    groups = s.groupby(["model", "ym"])
    np.testing.assert_allclose(groups[["full", "without", "ep"]].sum(), 1, atol=1e-10)
    np.testing.assert_allclose(
        (s.full - s.without) * s.pool_return, s.allocation, atol=1e-10
    )
    np.testing.assert_allclose(
        s.full_contribution - s.without_contribution,
        s.allocation + s.within,
        atol=1e-10,
    )
    market = read("market").set_index("ym").pool_mean
    returns = read("trades").pivot(
        index="ym", columns=["score", "policy"], values="ret"
    )
    for row in read("states").itertuples():
        mask = market > 0 if row.state == "positive" else market <= 0
        delta = (
            returns.loc[mask, (row.score, row.policy)]
            - returns.loc[mask, ("EP", row.policy)]
        )
        assert len(delta) == row.months
        np.testing.assert_allclose(delta.mean(), row.vs_ep, atol=1e-10)
