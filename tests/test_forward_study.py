from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from Code.inference import primary_statistics
from tools.forward.eval import quintiles
from tools.forward.score import split

ROOT = Path("output/report/forward")


def test_size_quintiles():
    d = pd.DataFrame({"ym": ["a"] * 101 + ["b"] * 9, "total_mv": [1] * 110})
    g = quintiles(d)
    for m in ("a", "b"):
        counts = g[d.ym == m].value_counts()
        assert len(counts) == 5 and counts.max() - counts.min() <= 1


def test_exit_before_first_signal():
    months = pd.period_range("2019-01", "2023-12", freq="M")
    d = pd.DataFrame(
        {
            "ym": months.strftime("%Y%m"),
            "t_signal": months.to_timestamp("M"),
            "t_exit": (months + 2).to_timestamp(),
            "ret_open_1m": 0.1,
        }
    )
    d.loc[d.ym == "202211", "t_exit"] = pd.Timestamp("2023-01-31")
    train, _, _ = split(d, 2023)
    assert train.ym.max() == "202210"


@pytest.mark.parametrize("period,start", [("development", 2020), ("holdout", 2023)])
def test_paths(period, start):
    def read(name):
        return pd.read_csv(ROOT / period / (name + ".csv"), dtype={"ym": str})

    months = pd.period_range(f"{start}-01", periods=36, freq="M")
    sample = read("sample")
    assert sample.ym.tolist() == months.strftime("%Y%m").tolist()
    assert (sample.extra <= sample.pool).all()
    for label in ("core", "extra"):
        folds = read(label + "_folds")
        assert (folds.last_exit < folds["asof"]).all()
        assert (
            folds.scored.sum() == sample["pool" if label == "core" else "extra"].sum()
        )
    for name, summary in [
        ("core_monthly", "core_summary"),
        ("extra_monthly", "extra_summary"),
        ("styles", "style_summary"),
        ("extra_styles", "extra_style_summary"),
    ]:
        ref = read(summary).set_index(["mode", "score"])
        for key, g in read(name).groupby(["mode", "score"]):
            assert g.ym.tolist() == sample.ym.tolist()
            nav = (1 + g.ret).cumprod()
            np.testing.assert_allclose(nav, g.nav, rtol=1e-9)
            np.testing.assert_allclose(
                nav.iloc[-1] ** (1 / 3) - 1, ref.loc[key, "net"], atol=1e-10
            )
    v = read("core_monthly")
    ic = v[v["mode"] == "standard"].pivot(index="ym", columns="score", values="ic")
    r = v.pivot(index="ym", columns=["score", "mode"], values="ret")
    diff = read("differences").set_index("ym")
    calc = np.column_stack(
        [
            ic.R3 - ic.R1,
            ic.RF3 - ic.R3,
            r["RF3", "standard"] - r["R3", "standard"],
            r["RF3", "buffer"] - r["RF3", "standard"],
        ]
    )
    np.testing.assert_allclose(diff, calc, atol=1e-10)
    if start == 2023:
        d = diff[["P1", "P2"]].copy()
        d.index = months
        ref = read("inference").set_index("pair")
        np.testing.assert_allclose(
            primary_statistics(d, months).holm, ref.holm, atol=1e-9, equal_nan=True
        )
        assert ref.loc[["P3", "P4"], "p"].isna().all()
