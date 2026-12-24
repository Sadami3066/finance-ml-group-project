import numpy as np
import pandas as pd
import pytest

from Code.forward_eval import paired, replay
from Code.forward_fit import X, Y, choose, fold


def monthly():
    m = pd.period_range("2017-01", "2020-12", freq="M")
    return pd.DataFrame(
        {
            "ym": m.strftime("%Y%m"),
            "ts_code": "A",
            "t_signal": m.to_timestamp("M"),
            "t_exit": (m + 2).to_timestamp(),
            Y: 0.01,
            **{x: np.arange(len(m)) for x in X},
        }
    )


def test_missing_label_not_used_in_training_or_to_filter_forecasts():
    p = monthly()
    p.loc[p.ym.isin(["201901", "202001"]), Y] = np.nan
    tr, va, _ = fold(p, 2020)
    assert "201901" not in tr.ym.values
    assert "202001" in va.ym.values


def test_only_realized_history():
    p = monthly()
    tr, va, w = fold(p, 2020)
    assert tr.ym.nunique() == 35 and tr.ym.max() == "201911"
    assert tr.t_exit.max() < va.t_signal.min() and np.isclose(w.sum(), 1)
    p.loc[p.ym == "201911", "t_exit"] = va.t_signal.min()
    assert fold(p, 2020)[0].ym.max() == "201910"
    with pytest.raises(ValueError):
        fold(p, 2023)


def test_ties_and_incomplete_grid():
    h = pd.DataFrame({"complex": [0.01] * 12, "simple": [0.00999] * 12})
    ranks = {"complex": 0, "simple": 1}
    assert choose(h, ranks) == "simple"
    with pytest.raises(ValueError):
        choose(h.iloc[:-1], ranks)
    h.loc[1, "simple"] = np.nan
    with pytest.raises(ValueError):
        choose(h, ranks)


def test_switch_cost_and_conservation():
    p = pd.DataFrame(
        {
            "ym": ["202012"] * 2 + ["202101"] * 2,
            "ts_code": ["A", "B"] * 2,
            "rule": [1, 0, 0, 1],
            Y: 0.0,
        }
    )
    z = replay(p, "rule")
    assert np.isclose(z.nav.iloc[-1], (1 - 0.001) / (1 + 0.001) ** 2)
    assert z.turnover.iloc[-1] > 1.99


def test_paired_not_stock_rows():
    assert paired(pd.Series(np.ones(36)))["low"] == 1
    with pytest.raises(ValueError):
        paired(pd.Series(np.ones(37)))
