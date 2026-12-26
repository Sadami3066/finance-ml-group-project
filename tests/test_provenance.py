from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tools.provenance.prices import classify, inspect_sample
from tools.provenance.refit import normalize, repair

OUT = Path("output/report/provenance")


def test_event_belongs_to_exit_not_entry():
    factors = pd.DataFrame({"dividOperateDate": [2]})
    assert classify(2, 3, 1.0, 1.0, 1.02, factors) == "no_factor_change"
    assert classify(1, 2, 1.0, 1.03, 1.0, factors) == "raw_matches"
    assert classify(1, 2, 1.0, 1.03, 1.01, factors) == "other_factor"
    assert classify(1, 2, 1.0, 1.03, np.nan, factors) == "unpaired"


def test_no_price_substitution():
    days = pd.date_range("2020-01-01", periods=3)
    raw = pd.DataFrame(
        {
            "date": days,
            "open": [8, 10, 12],
            "code": "sh.600000",
            "volume": [2, 0, 3],
            "tradestatus": [1, 0, 1],
            "isST": 0,
            "adjustflag": 3,
        }
    )
    cal = pd.DataFrame({"t_enter": days[:1], "t_exit": days[1:2]})
    result = inspect_sample("sh.600000", raw, raw.assign(adjustflag=1), cal)
    assert pd.isna(result.adjusted.iloc[0]) and result.exit_state.iloc[0] == "halt"


def test_repair_is_date_and_version_specific():
    frames = []
    for year, date, val in [(2019, "2020-04-28", 0.0844), (2020, "2021-04-29", 0.0889)]:
        signals = pd.date_range(f"{year + 1}-04-30", periods=12, freq="ME")
        for code, roe in [("002871.SZ", val), ("OTHER", 0.1), ("THIRD", 0.05)]:
            frames.append(
                pd.DataFrame(
                    {
                        "ts_code": code,
                        "roe": roe,
                        "t_signal": signals,
                        "ym": signals.strftime("%Y%m"),
                        "published": pd.Timestamp(date),
                        "updated": pd.Timestamp("2023-01-17"),
                        "fiscal": pd.Timestamp(f"{year}-12-31"),
                    }
                )
            )
    p = pd.concat(frames, ignore_index=True)
    p["z_roe"] = normalize(p.roe, p.ym)
    fixed = repair(p)
    assert set(fixed.loc[fixed.roe.ne(p.roe), "roe"]) == {0.0826, 0.085}
    assert fixed.loc[fixed.ts_code == "OTHER", "roe"].eq(0.1).all()
    with pytest.raises(AssertionError):
        repair(fixed)
    with pytest.raises(ValueError):
        repair(p.assign(updated=pd.Timestamp("2020-01-01")))


def test_development_aggregates():
    sample = pd.read_csv(OUT / "sample.csv")
    assert sample.slots.sum() == 1080 and sample.tickers.sum() == 30
    assert sample.paired.sum() == 751 and sample.over.sum() == 21
    check = pd.read_csv(OUT / "crosscheck.csv")
    assert check.n.sum() == 55 and check.raw_equal.eq(check.n).all()
    roe = pd.read_csv(OUT / "roe.csv")
    assert roe.rows.sum() == 82228 and roe.corrected.sum() == 24
    assert (roe.rows == roe.unverified + roe.original_match + roe.corrected).all()
    contrasts = pd.read_csv(OUT / "contrasts.csv")
    original = pd.read_csv("output/tables/paired.csv")
    pd.testing.assert_frame_equal(
        contrasts[contrasts.scenario == "original"][original.columns], original
    )
    assert len(contrasts) == 10
    assert (
        contrasts[contrasts.pair.isin(["P3", "P4"])].eval("low < 0 and high > 0").all()
    )
