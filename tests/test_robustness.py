from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from Code.forward_eval import paired
from tools.forward import robustness

DIAG = Path("output/report/forward/diagnostics")


def test_block_bootstrap_matches_frozen_paired_helper():
    x = pd.Series(np.random.default_rng(123).normal(0.001, 0.02, 36))
    expected = paired(x)
    actual = robustness.paired_summary(x)
    for key in ("mean", "without_best", "low", "high"):
        np.testing.assert_allclose(actual[key], expected[key], rtol=0, atol=1e-15)
    assert actual["wins"] == expected["wins"]
    assert actual["tied"] == expected["tied"]


def test_block_bootstrap_rejects_incomplete_series():
    with pytest.raises(ValueError):
        robustness.block_bootstrap_means(np.arange(3.0))
    with pytest.raises(ValueError):
        robustness.paired_summary(pd.Series([0.1, np.nan]))


def test_checked_in_robustness_tables_match_builder():
    tables = robustness.build(Path("."))
    assert set(tables) == {
        "mechanism_stability",
        "mechanism_stability_summary",
        "weighting_pairs",
        "alpha_intervals",
    }
    for name, frame in tables.items():
        checked_in = (DIAG / f"{name}.csv").read_text(encoding="utf-8")
        assert checked_in == robustness.csv_text(frame), name


def test_mechanism_stability_separates_stable_and_holdout_only_patterns():
    summary = pd.read_csv(DIAG / "mechanism_stability_summary.csv").set_index("feature")
    # EP and ROE top-group underperformance appears in both periods.
    for feature in ("z_ep", "z_roe"):
        assert summary.loc[feature, "q5_minus_peak_dev"] < 0
        assert summary.loc[feature, "q5_minus_peak_holdout"] < 0
        assert summary.loc[feature, "rf3_minus_r3_q5_share_dev"] < 0
        assert summary.loc[feature, "rf3_minus_r3_q5_share_holdout"] < 0

    # The RF3-vs-R3 momentum top-group cut is holdout-only.
    assert summary.loc["z_mom", "peak_quintile_dev"] == 4
    assert summary.loc["z_mom", "peak_quintile_holdout"] == 3
    assert summary.loc["z_mom", "rf3_minus_r3_q5_share_dev"] > 0
    assert summary.loc["z_mom", "rf3_minus_r3_q5_share_holdout"] < -0.10


def test_weighting_pairs_expose_uncertain_value_weighted_return_gap():
    pairs = pd.read_csv(DIAG / "weighting_pairs.csv")
    holdout_vw = pairs[(pairs.period == "holdout") & (pairs.weight == "VW")].iloc[0]
    assert holdout_vw["mean"] == pytest.approx(0.0012970877031, abs=1e-12)
    assert holdout_vw["wins"] == 14
    assert holdout_vw["low"] < 0 < holdout_vw["high"]
    holdout_ew = pairs[(pairs.period == "holdout") & (pairs.weight == "EW")].iloc[0]
    assert holdout_ew["wins"] == 24
    assert holdout_ew["low"] < 0 < holdout_ew["high"]


def test_alpha_intervals_are_symmetric_and_cover_zero():
    alpha = pd.read_csv(DIAG / "alpha_intervals.csv")
    assert len(alpha) == 16
    assert (alpha["ci_low"] < 0).all() and (alpha["ci_high"] > 0).all()
    np.testing.assert_allclose(
        alpha["ci_high"] - alpha["alpha_ann"],
        alpha["alpha_ann"] - alpha["ci_low"],
        atol=1e-12,
    )
    assert (alpha["mde_80_ann"] > 0).all()
    rf3_vw = alpha[(alpha.weight == "VW") & (alpha.score == "RF3")].iloc[0]
    assert rf3_vw["alpha_ann"] == pytest.approx(0.0286415140867, abs=1e-10)
    assert rf3_vw["ci_low"] < 0 < rf3_vw["ci_high"]
