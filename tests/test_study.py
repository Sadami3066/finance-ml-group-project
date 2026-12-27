from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from Code.forward_fit import X, Y
from Code.portfolio import rebalance, select
from tools.models.evaluate import MODELS
from tools.study.daily import features, schedule, summary, targets
from tools.study.full import neutral, performance, weights

OUT = Path("output/report/study")


def test_exposures():
    rng = np.random.default_rng(101)
    d = pd.DataFrame(rng.normal(size=(60, len(MODELS))), columns=MODELS)
    d["l1_code"] = np.repeat([0, 1, 2], 20)
    d["ln_mv"] = rng.normal(size=60)
    r = neutral(d)
    np.testing.assert_allclose(r.mean(), 0, atol=1e-10)
    np.testing.assert_allclose(r.std(ddof=0), 1)
    np.testing.assert_allclose(r.groupby(d.l1_code).sum(), 0, atol=1e-10)
    np.testing.assert_allclose(d.ln_mv @ r, 0, atol=1e-10)


def test_sector_and_penalty():
    s = np.arange(1000) % 5
    past = np.ones(1000) / 1000
    mu = np.linspace(-0.002, 0.002, 1000)
    free = weights(mu, past, s, 0)
    paid = weights(mu, past, s, 0.001)
    np.testing.assert_allclose(np.bincount(s, weights=paid), 0.2)
    assert abs(paid - past).sum() < abs(free - past).sum()
    with pytest.raises(AssertionError):
        weights(mu[:10], past[:10], s[:10], 0)


def test_trade_math():
    h, c, b, _ = rebalance(np.zeros(2), 1, [0, 1], 0.001)
    np.testing.assert_allclose(b, 0.5 / 1.001)
    drift = h * [1.1, 0.9]
    h, c, b, s = rebalance(drift, c, [0, 1], 0.001)
    np.testing.assert_allclose(s, [0.05 / 1.001, 0])
    np.testing.assert_allclose(b, [0, 0.05 * 0.999 / 1.001**2], atol=1e-12)
    assert h.sum() + c == pytest.approx(drift.sum() - 0.001 * (s + b).sum())
    assert select(list("ABCDEFGHIJ"), {"B", "C"}, True) == ["B", "C"]
    assert performance(np.array([-0.2, 0.1]))[1] == pytest.approx(-0.2)


def test_halt_breaks_reversal():
    d = pd.DataFrame(
        {
            "close": np.arange(1, 23),
            "open": 1.0,
            "amount": 1.0,
            "volume": 1.0,
            "turn": 1.0,
            "tradestatus": 1,
        }
    )
    assert features(d).iloc[-1].reversal == pytest.approx(1 - 22 / 17)
    d.loc[20, "volume"] = 0
    f = features(d)
    assert pd.isna(f.iloc[-1].reversal) and pd.isna(f.iloc[20].open)
    assert pd.notna(f.iloc[-1].vol)


def test_asof_and_missing_open():
    dates = pd.bdate_range("2020-01-01", periods=50)
    p = pd.DataFrame(
        dict(t_signal=dates[[0, 24]], ts_code="A", **{k: [1, 2] for k in X})
    )
    prices = pd.DataFrame({"A": np.arange(1.0, 51)}, index=dates)
    prices.iloc[2] = np.nan
    s = schedule(p, prices)
    assert s.iloc[0][Y] == pytest.approx(22 / 2 - 1)
    assert pd.isna(s.iloc[1][Y])
    assert s.iloc[23][X[0]] == 1 and s.iloc[24][X[0]] == 2


def test_no_replacement():
    d = pd.DataFrame(
        dict(
            date=pd.Timestamp("2020-01-01"), score=[3, 2, 1], **{Y: [np.nan, 0.1, 0.3]}
        )
    )
    assert targets(d).index.tolist() == [0]
    t = summary(d, "small").iloc[0]
    assert t.thin == 1 and t.known == 0 and pd.isna(t.gross)


def test_public_reconciliation():
    r = pd.read_csv(OUT / "raw.csv")
    np.testing.assert_allclose(r.buy + r.sell, r.turnover, atol=1e-10)
    np.testing.assert_allclose(r.gross - r.drag, r.net, atol=1e-10)
    p = pd.read_csv(OUT / "primary.csv").set_index("ym")
    t = r.pivot(index="ym", columns=["score", "policy"], values="net")
    np.testing.assert_allclose(
        t["RF3", "standard"] - t["RIDGE3", "standard"], p.P3, atol=1e-10
    )
    np.testing.assert_allclose(
        t["RF3", "buffer"] - t["RF3", "standard"], p.P4, atol=1e-10
    )
    gap = pd.read_csv(OUT / "buffer.csv")
    np.testing.assert_allclose(gap.gross - gap.drag, gap.net, atol=1e-10)


def test_monthly_blocks_require_continuity():
    from tools.study.daily import block_difference

    months = pd.period_range("202001", periods=35, freq="M").strftime("%Y%m")
    s = pd.Series(0.1, index=months)
    assert block_difference(s)["low"] == pytest.approx(0.1)
    assert np.isnan(block_difference(s.drop("202012"))["low"])


def test_yearly_purge_uses_actual_end():
    from tools.study.daily import fit

    dates = pd.date_range("2018-01-31", "2022-12-31", freq="ME")
    d = pd.DataFrame(
        dict(
            date=dates,
            end=dates + pd.Timedelta(days=41),
            ts_code="A",
            **{Y: 0.01, X[0]: 0.2},
        )
    )
    logs = []
    validation = fit(d, X[:1], "synthetic", logs)
    assert len(validation) == 36
    assert all(r["last_exit"] < r["first"] and r["purged"] == 1 for r in logs)


def test_public_daily_alignment():
    folds = pd.read_csv(OUT / "folds.csv")
    assert (folds.last_exit < folds["first"]).all() and folds.year.max() == 2022
    d = pd.read_csv(OUT / "daily.csv")
    assert d.groupby("run").ym.nunique().eq(36).all() and d.ym.max() == 202212
    for scope in ("sample", "liquid"):
        g = d[d.run.str.startswith(scope)]
        assert g.groupby("ym").pool.nunique().eq(1).all()
    e = pd.read_csv(OUT / "execution.csv")
    assert (e.common <= e.available).all() and (e.available <= e.targets).all()
    pairs = pd.read_csv(OUT / "daily_pairs.csv")
    assert pairs.query("left=='staged'")["mean"].iloc[0] == pytest.approx(
        (e.staged - e.single).mean()
    )
    assert (
        pd.read_csv(OUT / "common.csv")
        .query("run in ['daily','monthly','weekly']")
        .months.nunique()
        == 1
    )
