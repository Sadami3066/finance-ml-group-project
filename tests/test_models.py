from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from Code.forward_fit import Y, choose
from tools.models.evaluate import MODELS, groups
from tools.models.fit import GRIDS, past_ic, query_labels
from tools.models.tails import outcomes

OUT = Path("output/report/models")


def group_example():
    return pd.DataFrame(
        {
            "ym": ["202001"] * 5 + ["202002"] * 3,
            "ts_code": list("ABCDEABC"),
            Y: [-0.02, 0, 0, 0.03, 0.06, 0.8, 0.7, 0.6],
        }
    )


def test_month_local_relevance_and_failures():
    d = group_example()
    lengths, labels = query_labels(d)
    assert lengths.tolist() == [5, 3]
    assert labels.tolist() == [0, 2, 2, 3, 4, 4, 3, 1]
    changed = d.copy()
    changed.loc[5:, Y] *= -1
    assert query_labels(changed)[1][:5].tolist() == labels[:5].tolist()
    for bad in [
        d.iloc[::-1],
        d.iloc[[0, 5, 1]],
        pd.concat([d, d]),
        d.assign(**{Y: np.nan}),
    ]:
        with pytest.raises(ValueError):
            query_labels(bad)


def test_exact_fit_boundary_is_excluded():
    d = pd.DataFrame(
        {
            "ym": ["201911", "201912", "202001"],
            "t_exit": pd.to_datetime(["2020-01-02", "2020-02-03", "2020-03-02"]),
        }
    )
    ic = pd.DataFrame({"test": [0.1, 0.2, 0.3]}, index=d.ym)
    assert past_ic(ic, d, pd.Timestamp("2020-02-03")).index.tolist() == ["201911"]


def test_ranking_precedes_missing_and_ties_use_code():
    d = pd.DataFrame(
        {
            "ym": ["202001"] * 6,
            "ts_code": list("BACDEF"),
            "score": [1, 1, 1, 0, -1, -2],
            Y: [np.nan, 5, 4, 3, 2, 1],
        }
    )
    q = groups(d, "score")
    assert (q["top_known"], q["top_missing"], q["top_hits"]) == (1, 1, 1)
    assert q["q5"] == 5
    assigned = outcomes(d)
    assert pd.isna(assigned.iloc[0])
    assert assigned.iloc[1] == "high" and assigned.iloc[-1] == "low"


def test_reselect_and_reconcile_all_published_months():
    monthly = pd.read_csv(OUT / "monthly.csv")
    candidates = pd.read_csv(OUT / "candidates.csv", index_col="ym")
    folds = pd.read_csv(OUT / "folds.csv")
    assert (
        len(monthly) == 36 * len(MODELS) and len(folds) == 21 and len(candidates) == 60
    )
    for row in folds.itertuples():
        history = candidates.loc[: row.last_inner]
        assert row.inner_months == len(history)
        assert row.last_train_exit < row.asof and row.last_inner_exit < row.asof
        if row.model in GRIDS:
            assert choose(history, GRIDS[row.model]) == row.setting
        if row.model == "MATCHED":
            reg = folds[(folds.year == row.year) & (folds.model == "GB")].setting.item()
            assert row.setting == reg.replace("GB_", "LAMBDA_")
        data = monthly[(monthly.model == row.model) & (monthly.ym // 100 == row.year)]
        np.testing.assert_allclose(
            data.ic, candidates.loc[data.ym, row.setting], atol=1e-11, rtol=0
        )
        assert row.inner_ic == pytest.approx(history[row.setting].mean())
        assert row.outer_ic == pytest.approx(data.ic.mean())
        assert row.without_best == pytest.approx((data.ic.sum() - data.ic.max()) / 11)


def test_summary_returns_and_attribution():
    trades = pd.read_csv(OUT / "trades.csv")
    s = pd.read_csv(OUT / "summary.csv").set_index("model")
    tails = pd.read_csv(OUT / "tails.csv").query('year=="all"').set_index("score")
    costs = pd.read_csv(OUT / "costs.csv")
    assert len(costs) == 210
    for score in MODELS:
        r = trades[(trades.policy == "standard") & (trades.score == score)]
        assert len(r) == 36
        assert (1 + r.ret).prod() ** (1 / 3) - 1 == pytest.approx(
            s.loc[score, "net_cagr"]
        )
        assert tails.loc[score, "high"] == pytest.approx(s.loc[score, "hit"])
        assert tails.loc[score].filter(like="contribution").sum() == pytest.approx(
            s.loc[score, "q5"]
        )
    assert s.loc[["LAMBDA", "MATCHED"], "mse"].isna().all()
