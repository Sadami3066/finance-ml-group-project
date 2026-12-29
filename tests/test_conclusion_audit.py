from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tools.forward import conclusion_audit

OUT = Path("output/report/forward/robustness")


def test_hac_mean_reproduces_frozen_p2_inference():
    diffs = pd.read_csv("output/report/forward/holdout/differences.csv")
    ref = pd.read_csv("output/report/forward/holdout/inference.csv").set_index("pair").loc["P2"]
    result = conclusion_audit.hac_mean(diffs["P2"])
    np.testing.assert_allclose(result["mean"], ref["mean"], rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(result["hac_se"], ref["se"], rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(result["hac_z"], ref["z"], rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(result["hac_p"], ref["p"], rtol=1e-10, atol=1e-12)


def test_bh_qvalues_small_known_example_and_validation():
    p = pd.Series([0.01, 0.04, 0.03, 0.005])
    np.testing.assert_allclose(
        conclusion_audit.bh_qvalues(p), [0.02, 0.04, 0.04, 0.02]
    )
    with pytest.raises(ValueError):
        conclusion_audit.bh_qvalues(pd.Series([0.1, np.nan]))
    with pytest.raises(ValueError):
        conclusion_audit.bh_qvalues(pd.Series([-0.1, 0.5]))


def test_checked_in_conclusion_audit_tables_match_builder():
    tables = conclusion_audit.build(Path("."))
    assert set(tables) == {
        "p2_time_stability",
        "alpha_fdr",
        "alpha_fdr_summary",
        "cost_decay",
        "cost_decay_summary",
    }
    for name, frame in tables.items():
        checked_in = (OUT / f"{name}.csv").read_text(encoding="utf-8")
        assert checked_in == conclusion_audit.csv_text(frame), name


def test_p2_time_stability_exposes_2023_concentration():
    stability = pd.read_csv(OUT / "p2_time_stability.csv").set_index("sample")
    assert stability.loc["full_holdout", "mean"] == pytest.approx(0.0140689247155, abs=1e-12)
    assert stability.loc["year_2023", "mean"] > stability.loc["year_2024", "mean"] * 2
    assert stability.loc["year_2023", "wins"] == 9
    assert stability.loc["exclude_2023", "hac_p"] == pytest.approx(0.0727590845685, abs=1e-10)
    assert stability.loc["exclude_2023", "mean"] < stability.loc["full_holdout", "mean"]
    assert stability.loc["drop_best_3", "mean"] == pytest.approx(0.00859159361408, abs=1e-12)


def test_alpha_fdr_reports_nominal_vs_adjusted():
    summary = pd.read_csv(OUT / "alpha_fdr_summary.csv").set_index("period")
    holdout = summary.loc["holdout"]
    assert holdout["tests"] == 128
    assert holdout["nominal_norm_lt_05"] == 6
    assert holdout["nominal_norm_lt_05_positive"] == 0
    assert holdout["nominal_norm_lt_05_negative"] == 6
    assert holdout["fdr_norm_lt_05"] == 0
    assert summary.loc["development", "fdr_norm_lt_05"] == 10

    alpha = pd.read_csv(OUT / "alpha_fdr.csv")
    assert len(alpha) == 256
    assert (alpha["q_norm"] >= alpha["alpha_p_norm"] - 1e-15).all()
    assert alpha["q_norm"].notna().all()


def test_cost_decay_shows_value_weighted_edge_is_fee_sensitive():
    summary = pd.read_csv(OUT / "cost_decay_summary.csv").set_index("weight")
    assert summary.loc["VW", "share_of_0bp_gap_at_50bp"] < 0.2
    assert summary.loc["EW", "share_of_0bp_gap_at_50bp"] > 0.6
    assert summary["positive_all_grid"].all()
    cost = pd.read_csv(OUT / "cost_decay.csv")
    assert sorted(cost["bps"].unique()) == [0, 5, 10, 20, 50]
    vw = cost[cost.weight == "VW"].set_index("bps")
    assert vw.loc[50, "rf3_minus_r3_pp"] == pytest.approx(0.3148051685, abs=1e-9)
    assert vw.loc[50, "rf3_minus_pool_pp"] > 0
