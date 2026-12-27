"""Reconcile development contrasts without changing model or sample choices."""

from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_fit import KEY, Y, rank_ic

ROOT = Path("output/report/study")


def review():
    months = pd.period_range("2020-01", periods=36, freq="M").strftime("%Y%m")
    d = pd.read_csv(ROOT / "primary.csv", dtype={"ym": str}).set_index("ym")
    assert d.index.equals(months) and np.isfinite(d).all().all()
    base = Path(".private/provenance")
    scores = pd.read_parquet(base / "refit/base/scores.parquet")
    labels = pd.read_parquet(base / "results/features.parquet", columns=[*KEY, Y])
    v = scores.merge(labels, on=KEY, validate="1:1")
    assert len(scores) == len(v) == 82228 and v[Y].count() == 82103
    ic = rank_ic(v, ["EP", "RIDGE1", "RIDGE2", "RIDGE3", "RF3"])
    np.testing.assert_allclose(ic.EP, ic.RIDGE1)
    d["add_roe"] = ic.RIDGE2 - ic.RIDGE1
    d["add_mom"] = ic.RIDGE3 - ic.RIDGE2
    raw = pd.read_csv(ROOT / "raw.csv", dtype={"ym": str}).pivot(
        index="ym", columns=["score", "policy"], values="net"
    )
    rf = raw["RF3", "standard"]
    check = pd.DataFrame(
        {
            "P1": d.add_roe + d.add_mom,
            "P2": ic.RF3 - ic.RIDGE3,
            "P3": rf - raw["RIDGE3", "standard"],
            "P4": raw["RF3", "buffer"] - rf,
        }
    )
    np.testing.assert_allclose(check, d[check.columns], atol=1e-10)
    buf = (
        pd.read_csv(ROOT / "buffer.csv", dtype={"ym": str})
        .query("score=='RF3'")
        .set_index("ym")
    )
    d["gross_change"] = buf.gross
    d["drag_saved"] = -buf.drag
    np.testing.assert_allclose(d.gross_change + d.drag_saved, d.P4, atol=1e-10)
    rows = []
    for excluded in ["none", "2020", "2021", "2022"]:
        q = d[~d.index.str.startswith(excluded)]
        a, b = q.P2 > 0, q.P3 > 0
        rows.append(
            dict(
                excluded=excluded,
                months=len(q),
                both=(a & b).sum(),
                ic_only=(a & ~b).sum(),
                net_only=(~a & b).sum(),
                neither=(~a & ~b).sum(),
                **q.mean(),
            )
        )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print(review().to_csv(index=False, float_format="%.10g"), end="")
