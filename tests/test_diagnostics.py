from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from Code.inference import primary_statistics
from tools.forward.diagnostics import (
    build_panel_factors,
    hac_ols,
    rebalance_weighted,
    simulate_weighted,
)

DIAG = Path("output/report/forward/diagnostics")
SYM = Path("output/report/study/symmetric")


def test_rebalance_weighted_self_financing_and_cash_scaling():
    assets = np.array([0.4, 0.3, 0.0, 0.0])
    cash = 0.3
    fee = 0.001
    hold, new_cash, buy, sell = rebalance_weighted(
        assets, cash, np.array([0, 2, 3]), np.array([0.5, 0.3, 0.2]), fee
    )
    paid = (buy.sum() + sell.sum()) * fee
    assert new_cash >= 0.0
    np.testing.assert_allclose(hold.sum() + new_cash, 1.0 - paid, atol=1e-12)
    assert hold[1] == 0.0
    # Weights after buying should preserve relative target proportions for bought positions
    assert hold[2] > hold[3] > 0.0


def test_hac_ols_intercept_matches_primary_statistics():
    rng = np.random.default_rng(123)
    cal = pd.period_range("2023-01", periods=36, freq="M")
    x = rng.normal(0.01, 0.03, size=36)
    diff = pd.DataFrame({"P1": x, "P2": x * 0.5}, index=cal)
    ref = primary_statistics(diff, cal).loc["P1"]
    res = hac_ols(x, np.ones((36, 1)), lags=4)
    np.testing.assert_allclose(res["beta"][0], ref["mean"], atol=1e-12)
    np.testing.assert_allclose(res["se"][0], ref["se"], atol=1e-12)
    np.testing.assert_allclose(res["t"][0], ref["z"], atol=1e-12)
    np.testing.assert_allclose(res["p_norm"][0], ref["p"], atol=1e-12)


def test_build_panel_factors_signal_date_membership():
    # Missing future label must NOT shift signal-date 30% cutoffs.
    df = pd.DataFrame(
        {
            "ym": ["202301"] * 10,
            "ts_code": [f"00000{i}.SZ" for i in range(10)],
            "total_mv": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
            "ep_neutral_z": np.linspace(-1, 1, 10),
            "ret_open_1m": [np.nan, 0.10, 0.20, 0.0, 0.0, 0.0, 0.0, 0.01, 0.02, 0.03],
        }
    )
    fac = build_panel_factors(df).iloc[0]
    # Smallest 30% (ceil(3)=3) are codes 0,1,2 -> observed are 1 (mv=2, r=0.10) & 2 (mv=3, r=0.20)
    # Largest 30% are codes 7,8,9 -> mv=8,9,10, r=0.01,0.02,0.03
    small_vw = (2 * 0.10 + 3 * 0.20) / 5
    big_vw = (8 * 0.01 + 9 * 0.02 + 10 * 0.03) / 27
    np.testing.assert_allclose(fac["smb_vw"], small_vw - big_vw, atol=1e-12)
    np.testing.assert_allclose(fac["smb_ew"], 0.15 - 0.02, atol=1e-12)


def test_simulate_weighted_vw_favors_large_cap():
    df = pd.DataFrame(
        {
            "ym": ["202301"] * 5,
            "ts_code": ["A", "B", "C", "D", "E"],
            "total_mv": [100.0, 1.0, 1.0, 1.0, 1.0],
            "score": [5.0, 4.0, 3.0, 2.0, 1.0],
            "ret_open_1m": [0.10, -0.10, 0.0, 0.0, 0.0],
        }
    )
    # Top 20% of 5 = 1 stock, so use POOL to test EW vs VW across all 5
    ew = simulate_weighted(df, "POOL", "EW", 0).iloc[0]
    vw = simulate_weighted(df, "POOL", "VW", 0).iloc[0]
    np.testing.assert_allclose(ew.ret, 0.0, atol=1e-12)
    np.testing.assert_allclose(vw.ret, (100 * 0.10 - 1 * 0.10) / 104, atol=1e-12)


@pytest.mark.parametrize("period", ["development", "holdout"])
def test_diagnostic_tables_complete_and_consistent(period):
    required = [
        "weighting_summary",
        "weighting_costs",
        "weighting_monthly",
        "factors_monthly",
        "alpha_regression",
        "p2_style_summary",
        "p2_style_pairs",
        "size_weights",
        "mechanism_1d",
        "mechanism_2d",
        "r2_oos",
        "quintiles",
        "ic_decay",
        "stress_events",
    ]
    for name in required:
        p = DIAG / f"{name}.csv"
        assert p.is_file(), f"Missing {p}"
        df = pd.read_csv(p)
        assert "ts_code" not in df.columns
        sub = df[df["period"] == period]
        assert not sub.empty

    # Verify size_weights rows sum to 1
    sw = pd.read_csv(DIAG / "size_weights.csv")
    sw = sw[sw.period == period]
    np.testing.assert_allclose(
        sw[["mv_q1", "mv_q2", "mv_q3", "mv_q4", "mv_q5"]].sum(axis=1), 1.0, atol=1e-10
    )

    # Verify weighting_monthly nav reconciles with ret and weighting_summary cagr
    wm = pd.read_csv(DIAG / "weighting_monthly.csv", dtype={"ym": str})
    ws = pd.read_csv(DIAG / "weighting_summary.csv")
    ws10 = ws[(ws.period == period) & (ws.bps == 10)].set_index(["weight", "score"])
    for (w, s), g in wm[wm.period == period].groupby(["weight", "score"]):
        assert len(g) == 36
        nav = (1.0 + g.ret).cumprod()
        np.testing.assert_allclose(nav, g.nav, rtol=1e-9)
        np.testing.assert_allclose(
            nav.iloc[-1] ** (1.0 / 3.0) - 1.0, ws10.loc[(w, s), "cagr"], atol=1e-10
        )

    # Verify h=1 IC in ic_decay matches frozen core_summary IC
    dec = pd.read_csv(DIAG / "ic_decay.csv")
    h1 = dec[(dec.period == period) & (dec.horizon == 1)].set_index("score")
    ref = pd.read_csv(Path("output/report/forward") / period / "core_summary.csv")
    ref = ref[ref["mode"] == "standard"].set_index("score")
    for score in h1.index:
        np.testing.assert_allclose(h1.loc[score, "ic_all"], ref.loc[score, "ic"], atol=1e-10)


def test_symmetric_dev_sensitivity_tables_exist():
    for name in ("folds", "paired_compare", "model_compare"):
        p = SYM / f"{name}.csv"
        assert p.is_file()
        df = pd.read_csv(p)
        assert "ts_code" not in df.columns
        assert not df.empty
    folds = pd.read_csv(SYM / "folds.csv")
    assert folds.year.tolist() == [2020, 2021, 2022]
