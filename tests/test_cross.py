import numpy as np
import pandas as pd
import pytest

from Code.panel import Y
from tools.study.cross import price_features


def sample():
    months = pd.period_range("2015-01", periods=13, freq="M")
    d = pd.DataFrame(
        {
            "ym": months.strftime("%Y%m"),
            "ts_code": "a",
            "t_exit": (months + 2).to_timestamp(),
        }
    )
    d[Y] = np.arange(13) / 100
    p = pd.DataFrame(
        {
            "ym": ["201601"],
            "ts_code": ["a"],
            "t_signal": [pd.Timestamp("2016-01-29")],
            "mom_open": [(1 + d[Y][:11]).prod() - 1],
        }
    )
    return d, p


def test_uses_only_last_eleven_settled_returns():
    d, p = sample()
    d.loc[11:, Y] = [100, np.nan]
    rev, vol = price_features(d, p)
    assert rev[0] == -0.1
    assert vol[0] == pytest.approx(d[Y][:11].std())


def test_missing_is_not_skipped():
    d, p = sample()
    with pytest.raises(ValueError, match="Incomplete window"):
        price_features(d.drop(index=4), p)


def test_exit_on_signal_is_unavailable():
    d, p = sample()
    d.loc[10, "t_exit"] = p.t_signal[0]
    with pytest.raises(ValueError, match="Unsettled"):
        price_features(d, p)


def test_published_cross_paths():
    from pathlib import Path

    from Code.forward_eval import paired
    from tools.study.cross import MODELS, SETS

    root = Path("output/report/cross")
    d = pd.read_csv(root / "monthly.csv", dtype={"ym": str})
    summary = pd.read_csv(root / "summary.csv").set_index(["model", "inputs"])
    diffs = pd.read_csv(root / "paired.csv").set_index(["model", "metric", "contrast"])
    controls = pd.read_csv(root / "controls.csv", dtype={"ym": str})
    months = pd.period_range("2020-01", "2022-12", freq="M").strftime("%Y%m").tolist()
    assert len(d) == 36 * 16 and len(summary) == 16
    for m in MODELS:
        paths = {}
        for key in SETS:
            x = d[(d.model == m) & (d.inputs == key)].reset_index(drop=True)
            paths[key] = x
            assert x.ym.tolist() == months
            nav = (1 + x.ret).cumprod()
            np.testing.assert_allclose(nav, x.nav, rtol=1e-10)
            row = summary.loc[m, key]
            assert row.net_cagr == pytest.approx(nav.iloc[-1] ** (1 / 3) - 1)
            assert row.ic == pytest.approx(x.ic.mean())
            if key in ("B", "SP"):
                raw = controls[
                    (controls.variant == "raw") & (controls.score == m + "_" + key)
                ]
                np.testing.assert_allclose(
                    raw[["ic", "ret"]], x[["ic", "ret"]], atol=1e-10
                )
            if key != "B":
                for metric in ("ic", "ret"):
                    result = paired(x[metric] - paths["B"][metric])
                    for field, value in result.items():
                        assert diffs.loc[(m, metric, key), field] == pytest.approx(
                            value, abs=1e-10
                        )
