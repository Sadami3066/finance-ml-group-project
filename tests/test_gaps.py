from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tools.gaps.audit import FEE, inspect_quotes, trade

OUT = Path("output/report/gaps")


def test_halt_only_uses_previous_close():
    d = pd.DataFrame(
        {
            "tradestatus": [1, 0, 0, 1, 1],
            "volume": [8, 0, np.nan, 20, 0],
            "open": [9, 90, 99, 14, 18],
            "close": [10, 91, 98, 15, 16],
        },
        index=pd.date_range("2020-01-01", periods=5),
    )
    q = inspect_quotes(d)
    assert q.state.tolist() == ["open", "halt", "halt", "open", "unknown"]
    assert q.mark.iloc[:4].tolist() == [9, 10, 10, 14]
    assert pd.isna(q.mark.iloc[-1])
    assert q.next_trade.iloc[1] == d.index[3]
    with pytest.raises(ValueError):
        inspect_quotes(pd.concat([d, d]))


def test_locked_order_reserves_cash_and_no_fee():
    post, cash, buy, sell, locked = trade(
        np.zeros(2), 1, [0, 1], np.array([True, False])
    )
    assert post.tolist() == [0, 0.5]
    assert locked.tolist() == [0.5, 0]
    assert not sell.any()
    assert cash == pytest.approx(1 - buy.sum() * (1 + FEE))


def test_locked_holding_stays_outside_target_until_available():
    assets = np.array([0.8, 0.0])
    cash = 0.2
    for _ in range(2):
        assets, cash, buy, sell, locked = trade(
            assets, cash, [1], np.array([True, False])
        )
        assert locked[0] == -0.8 and assets[0] == 0.8
        assert sell[0] == buy[0] == 0
        assert assets[1] == pytest.approx(0.2 / (1 + FEE))
    assert trade(assets, cash, [1], np.array([False, False]))[3][0] == 0.8


def test_aggregate_reconciliation():
    c = pd.read_csv(OUT / "counts.csv")
    assert c[["total", "selected", "primary"]].sum().tolist() == [125, 42, 28]
    ref = pd.read_csv("output/tables/trades_base.csv")
    impact = pd.read_csv(OUT / "impact.csv")
    assert len(impact) == 18
    for row in impact[impact["mode"] == "median"].itertuples():
        series = ref[(ref.score == row.score) & (ref.policy == row.policy)]
        assert row.cagr == pytest.approx(series.nav.iloc[-1] ** (1 / 3) - 1)
        assert row.mean_turnover == pytest.approx(series.turnover.mean())
    p = pd.read_csv(OUT / "paired.csv")
    assert len(p) == 4 and (p.low < 0).all() and (p.high > 0).all()
    for row in p[p["mode"] == "median"].itertuples():
        r = ref.pivot(index="ym", columns=["score", "policy"], values="ret")
        rf = r["RF3", "standard"]
        diff = (
            rf - r["RIDGE3", "standard"]
            if row.comparison == "P3"
            else r["RF3", "buffer"] - rf
        )
        assert row.mean == pytest.approx(diff.mean())
