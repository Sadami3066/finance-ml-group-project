"""Synthetic fixtures only."""

import numpy as np
import pandas as pd
import pytest

from Code.inference import primary_statistics


def test_hac_against_matrix():
    cal = pd.period_range("200001", periods=36, freq="M")
    x = np.random.default_rng(391).normal(0.4, 1, len(cal))
    d = pd.DataFrame({"P1": x, "P2": 2 * x, "P3": 0.1}, index=cal)
    r = primary_statistics(d, cal)
    i = np.arange(len(x))
    kernel = np.maximum(0, 1 - abs(i[:, None] - i) / 5)
    u = x - x.mean()
    assert r.loc["P1", "se"] == pytest.approx(np.sqrt(u @ kernel @ u) / len(x))
    assert r.loc["P1", "block_low"] * 2 == pytest.approx(r.loc["P2", "block_low"])
    np.testing.assert_allclose(r.holm.iloc[:2], min(1, 4 * r.p.iloc[0]))
    assert r.loc["P3", "reason"] == "invalid_variance"
    assert r.loc["P4", "reason"] == "incomplete"
    assert r.iloc[2:][["p", "holm"]].isna().all().all()


def test_no_calendar_compression():
    cal = pd.period_range("200001", periods=36, freq="M")
    d = pd.DataFrame({"P1": np.arange(36)}, index=cal).drop(cal[3])
    assert primary_statistics(d, cal).p.isna().all()
    with pytest.raises(ValueError):
        primary_statistics(d, d.index)
    with pytest.raises(ValueError):
        primary_statistics(d.iloc[:12], cal[:12])
