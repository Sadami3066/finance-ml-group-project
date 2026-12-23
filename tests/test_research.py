import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import Ridge

from Code.models import choose, rank_ic, split
from Code.panel import Y, asof_roe, momentum
from Code.portfolio import rebalance, select


def test_calendar_window_and_gap():
    m = pd.period_range("2019-01", "2020-01", freq="M").strftime("%Y%m")
    d = pd.DataFrame({"ts_code": "A", "ym": m, Y: [0.01] * 11 + [0.8, -0.9]})
    assert momentum(d)[-1] == pytest.approx(1.01**11 - 1)
    assert np.isnan(momentum(d.drop(index=6))[-1])


def test_announcement_excludes_same_day_old_restatement_and_stale():
    d = pd.DataFrame(
        {
            "ym": ["202003", "202004", "202012", "202201"],
            "ts_code": "A",
            "t_signal": pd.to_datetime(
                ["2020-03-31", "2020-04-30", "2020-12-31", "2022-01-31"]
            ),
        }
    )
    a = pd.DataFrame(
        {
            "ts_code": "A",
            "ORG_CODE": "1",
            "roe": [0.10, -0.20, 0.35],
            "updated": pd.Timestamp("2021-01-01"),
            "published": pd.to_datetime(["2019-04-01", "2020-03-31", "2020-08-01"]),
            "fiscal": pd.to_datetime(["2018-12-31", "2019-12-31", "2017-12-31"]),
        }
    )
    g = asof_roe(d, a)
    assert g.roe[:3].tolist() == [0.10, -0.20, -0.20]
    assert np.isnan(g.roe.iloc[-1])


def test_no_immature_labels_and_month_balance():
    m = pd.period_range("2019-10", "2020-12", freq="M")
    p = pd.DataFrame(
        {
            "ym": m.strftime("%Y%m"),
            "t_signal": m.to_timestamp(how="end"),
            "t_exit": (m + 2).to_timestamp(),
            Y: 1.0,
        }
    )
    p = pd.concat([p, p.iloc[:1]], ignore_index=True)
    train, _, w = split(p, "2020")
    assert train.ym.max() == "201911"
    np.testing.assert_allclose(w.groupby(train.ym).sum(), [0.5, 0.5])
    # Closed form Ridge beta for month-balanced x=-1,1 with perfect y=x.
    x = (train.ym == "201911").astype(float) * 2 - 1
    model = Ridge(alpha=0.25).fit(x.to_numpy()[:, None], x, sample_weight=w)
    assert model.coef_[0] == pytest.approx(0.8)


def test_average_rank_ties_missing_and_constant():
    p = pd.DataFrame(
        {"ym": "202001", "a": [1, 1, 2, 3], "b": 0, Y: [1.0, 2.0, 3.0, np.nan]}
    )
    r = rank_ic(p, ["a", "b"]).iloc[0]
    assert r.a == pytest.approx(np.sqrt(0.75)) and np.isnan(r.b)


def test_tie_break_and_incomplete():
    m = pd.DataFrame(
        {"a": [0.101] * 36, "b": [0.10099] * 36, "c": [0.5] * 35 + [np.nan]}
    )
    assert choose(m, {"a": 0.1, "b": 1, "c": 10}, 0.0001) == "b"
    with pytest.raises(ValueError):
        choose(m.iloc[1:], {"a": 0.1}, 0.0001)


def test_buffer_and_shrinking_pool():
    order = list(range(1, 101))
    assert 21 not in select(order, {21}, False)
    assert 21 in select(order, {21}, True)
    assert select(order[:10], {1, 2, 3}, True) == [1, 2]


def test_first_buy_fee_and_no_terminal_sale():
    h, c, _b, s = rebalance(np.zeros(2), 1.0, [1], 0.001)
    assert h[1] == pytest.approx(1 / 1.001) and c >= 0 and s.sum() == 0
    assert (h[1] * 1.1 + c) == pytest.approx(1.1 / 1.001)


def test_drift_even_if_names_unchanged():
    h, c, b, s = rebalance(np.array([0.55, 0.45]), 0.0, [0, 1], 0.0)
    np.testing.assert_allclose(h, [0.5, 0.5])
    assert b.sum() + s.sum() == pytest.approx(0.10) and c == pytest.approx(0, abs=1e-12)


def test_exchange_cost_on_both_sides():
    h, c, b, s = rebalance(np.array([0.5, 0.5, 0.0]), 0.0, [0, 2], 0.001)
    assert s.sum() == 0.5 and c >= 0
    assert h.sum() + c == pytest.approx(1 - 0.001 * (b.sum() + s.sum()))
    assert not (b * s).any()
