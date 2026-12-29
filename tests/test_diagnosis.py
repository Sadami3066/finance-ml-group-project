import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import Ridge

from Code.settlement import Entitlement, auction, nav, targets
from tools.diagnosis.check_fit import ridge_predict
from tools.diagnosis.exposure import allocate, split_tail
from tools.diagnosis.snapshot import verify


def trade(q, cash, t, fee=0.0, ok=None, available=None, eligible=None):
    q = np.array(q, float)
    yes = np.ones(len(q), bool)
    return auction(
        q,
        np.ones(len(q)),
        cash,
        yes if eligible is None else np.array(eligible, bool),
        t,
        yes if ok is None else np.array(ok, bool),
        q if available is None else np.array(available, float),
        fee,
    )


def test_first_and_terminal():
    h = trade([0], 1, [0])
    assert nav(h.quantity, np.ones(1), h.cash) == 1
    assert nav(h.quantity, np.array([1.1]), h.cash) == pytest.approx(1.1)
    h = trade([0], 1.001, [0], 0.001)
    assert h.fees == pytest.approx(0.001)
    assert nav(h.quantity, np.array([1.1]), h.cash) == pytest.approx(1.1)
    with pytest.raises(ValueError):
        nav(h.quantity, np.array([np.nan]), h.cash)


def test_freeze_and_partial_sale():
    a = trade([0.8, 0], 0.2, [1], available=[0, 0])
    np.testing.assert_allclose(a.quantity, [0.8, 0.2])
    assert a.blocked_sell == 1
    b = trade([0.8, 0], 0.2, [1], available=[0.3, 0], fee=0.001)
    np.testing.assert_allclose(b.quantity, [0.5, (0.2 + 0.3 * 0.999) / 1.001])
    assert not (b.sales * b.purchases).any()
    assert b.cash >= 0
    # A sell-only restriction still permits buying, and vice versa.
    c = trade([1, 0], 0, [1], ok=[False, True])
    np.testing.assert_allclose(c.quantity, [0, 1])


def test_actual_buffer_and_no_substitution():
    a = trade([0] * 10, 1, [0, 2], ok=[i != 2 for i in range(10)])
    assert a.blocked_buy == 1 and a.cash == 0.5
    scores = np.arange(10.0, 0.0, -1)
    np.testing.assert_array_equal(targets(scores, a.quantity, True), [0, 1])
    old = np.zeros(100)
    old[20] = 1
    assert 20 in targets(-np.arange(100), old, True)
    assert 20 not in targets(-np.arange(100), old, False)
    old[:30] = 1
    np.testing.assert_array_equal(targets(scores, old[:10], True), [0, 1])
    np.testing.assert_array_equal(targets(np.array([5, 5, 2]), np.zeros(3), False), [0])


def test_no_signal_and_drift():
    t = targets(np.ones(3), np.array([1, 0, 1]), True)
    assert t is None
    a = trade([0.1, 0, 0.4], 0.5, t, eligible=[True, True, False])
    np.testing.assert_allclose(a.quantity, [0.1, 0, 0])
    assert a.cash == pytest.approx(0.9)
    b = trade([0.6, 0.4], 0, [0, 1])
    assert b.purchases.sum() + b.sales.sum() == pytest.approx(0.2)
    with pytest.raises(ValueError):
        targets(np.array([np.nan, 0]), np.zeros(2), False)


def test_corporate_action_and_restricted_cash():
    initial = Entitlement(10, 10, 0)
    ex = initial.convert(2, 1)
    assert (ex.shares, ex.mark, ex.receivable) == (20, 4.5, 10)
    assert ex.shares * ex.mark + ex.receivable == 100
    t = auction(
        np.array([20.0, 0]),
        np.array([4.5, 1]),
        0,
        np.ones(2, bool),
        [1],
        np.ones(2, bool),
        np.zeros(2),
        0,
        ex.receivable,
    )
    assert t.purchases.sum() == 0
    converted = ex.convert(0.5)
    delivered, cash = converted.pay(0)
    assert (delivered.shares, delivered.mark, delivered.receivable, cash) == (
        10,
        9,
        0,
        10,
    )
    assert delivered.pay(cash)[1] == 10
    with pytest.raises(ValueError):
        initial.convert(np.nan)


def test_weight_and_attribution():
    x = np.array([[1, 0], [2, 1], [0, 3]], float)
    y = np.array([2.0, 1.0, -1.0])
    w = np.array([0.5, 0.25, 0.25])
    np.testing.assert_allclose(
        ridge_predict(x, y, w, x, 0.01),
        Ridge(alpha=0.01).fit(x, y, sample_weight=w).predict(x),
    )
    assert allocate(1, 2, 4, 7) == (2, 4)
    assert split_tail(0.3, 0.2, -0.2, -0.1) == pytest.approx((-0.015, -0.025))


def test_public_numbers():
    root = "output/report/diagnosis/"
    d = pd.read_csv(root + "candidates.csv")
    assert len(d) == 12 and d["2021"].lt(0).all()
    assert set(d[d.proposed].setting) == {"ridge_0.001", "rf_5_500"}
    a = pd.read_csv(root + "execution.csv")
    assert len(a) == 504 and not a.duplicated(["score", "policy", "ym"]).any()
    np.testing.assert_allclose(a.delta, 0, atol=1e-10)
    for src, l, r in [
        ("effects", "industry", "size"),
        ("tail_split", "share", "severity"),
    ]:
        t = pd.read_csv(root + src + ".csv")
        np.testing.assert_allclose(t[l] + t[r], t.total, atol=1e-10)


def test_snapshot_change(tmp_path):
    file = tmp_path / "parameters"
    file.write_text("modified", encoding="utf-8")
    with pytest.raises(ValueError, match="mismatch"):
        verify(
            {
                "status": "development_review_only",
                "test_enabled": False,
                "public": {str(file): "old"},
            }
        )


def test_public_recompute():
    root = "output/report/diagnosis/"
    d = pd.read_csv(root + "execution.csv")
    r = d.pivot(index="ym", columns=["score", "policy"], values="ret")
    assert len(r) == 36
    rf = r["RF3", "standard"]
    expected = (
        pd.read_csv("output/report/provenance/contrasts.csv")
        .query("scenario=='corrected_halt'")
        .set_index("pair")
    )
    assert (rf - r["RIDGE3", "standard"]).mean() == pytest.approx(
        expected.loc["P3", "mean"]
    )
    assert (r["RF3", "buffer"] - rf).mean() == pytest.approx(expected.loc["P4", "mean"])
    c = pd.read_csv(root + "candidates.csv").set_index("setting")
    grid = pd.read_csv("output/report/models/candidates.csv").query(
        "202001<=ym<=202212"
    )
    np.testing.assert_allclose(c["mean"], grid[c.index].mean(), atol=1e-11)
    m = pd.read_csv(root + "signals.csv")
    annual = m.drop(columns="ym").groupby(m.ym // 100).mean()
    np.testing.assert_allclose(
        annual, pd.read_csv(root + "years.csv").set_index("year"), atol=1e-11
    )
    staged = pd.read_csv(root + "staged.csv")
    assert (staged.common <= staged.available).all()
    assert (staged.available <= staged.targets).all()
    assert staged.groupby("cohort").staged.count().eq(35).all()
