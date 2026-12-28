"""Independent arithmetic checks on stored results. Does not verify source vintages."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .models import SCORES, X
from .panel import Y
from .sources import digest


def check(src):
    if not __debug__:
        raise RuntimeError("Verification requires Python assertions enabled")
    ev = src / "evaluation"
    for path, sha in json.loads((src / "inputs.json").read_text(encoding="utf-8"))["files"].items():
        if digest(Path(path).read_bytes()) != sha:
            raise ValueError(f"Training inputs or code changed: {path}")
    for path, sha in json.loads((ev / "checksums.json").read_text(encoding="utf-8")).items():
        if digest(Path(path).read_bytes()) != sha:
            raise ValueError(f"Changed code or results: {path}")
    p = pd.read_parquet(src / "features.parquet")
    v = pd.read_parquet(src / "scores.parquet")
    d = pd.read_parquet(src / "development.parquet")
    missing = pd.read_csv(ev / "missing_labels.csv", dtype={"ym": str})
    assert missing[["ym", "ts_code"]].equals(
        v[v[Y].isna()][["ym", "ts_code"]].reset_index(drop=True)
    )
    expected = d[(d.ym >= "202001") & d.common]
    assert (
        v[["ym", "ts_code"]]
        .reset_index(drop=True)
        .equals(expected[["ym", "ts_code"]].reset_index(drop=True))
    )
    assert (p.published < p.t_signal).all() and (
        p.t_signal - p.published
    ).dt.days.max() <= 550
    assert v.ym.max() == "202212"
    # Direct product for two different month ends, including skipped periods.
    for end in ["202001", "202212"]:
        m = pd.Period(end, freq="M")
        start, stop = (m - 12).strftime("%Y%m"), (m - 2).strftime("%Y%m")
        hist = d[d.ym.between(start, stop)]
        assert hist.t_exit.max() < v.loc[v.ym.eq(end), "t_signal"].min()
        vals = (1 + hist[Y]).groupby(hist.ts_code).prod(min_count=11) - 1
        current = v[v.ym.eq(end)].set_index("ts_code")
        np.testing.assert_allclose(
            current.mom_open, vals.loc[current.index], atol=1e-11
        )
    ics = pd.read_csv(ev / "monthly_ic.csv", index_col=0)
    for month, g in v.dropna(subset=[Y]).groupby("ym"):
        for score in SCORES:
            np.testing.assert_allclose(
                spearmanr(g[score], g[Y]).statistic,
                ics.loc[int(month), score],
                atol=1e-12,
            )
    # Independent weighted normal equations (intercept unpenalized).
    sel = json.loads((src / "selection.json").read_text(encoding="utf-8"))
    for year, fold in sel["folds"].items():
        val = v[v.ym.str.startswith(year)]
        tr = p[p.t_exit.lt(val.t_signal.min()) & p[Y].notna()]
        assert len(tr) == fold["n"]
        for i in [1, 2, 3]:
            xx = np.column_stack([np.ones(len(tr)), tr[X[:i]]])
            weights = (1 / tr.ym.value_counts()).loc[tr.ym].to_numpy() / tr.ym.nunique()
            penalty = np.diag([0.0] + [float(sel["ridge"].split("_")[1])] * i)
            coef = np.linalg.solve(
                xx.T @ (weights[:, None] * xx) + penalty, xx.T @ (weights * tr[Y])
            )
            np.testing.assert_allclose(
                val[f"RIDGE{i}"], coef[0] + val[X[:i]] @ coef[1:], atol=1e-11
            )
    r = pd.read_csv(ev / "ideal_monthly.csv")
    assert len(r) == 36 * 9 * 5 * 3
    for _, g in r.groupby(["score", "policy", "bps", "assumption"]):
        assert g.ym.nunique() == 36 and g.cash.min() >= 0
        np.testing.assert_allclose((1 + g.ret).cumprod(), g.nav)
        np.testing.assert_allclose(
            (g.buys + g.sells) * g.bps / 10000, g.cost, atol=1e-12
        )
    # For zero fees the post-trade portfolio is exactly equal-weight.
    t = pd.read_parquet(ev / "ideal_targets.parquet")
    y = v[["ym", "ts_code", Y]].copy()
    y[Y] = y[Y].fillna(y.groupby("ym")[Y].transform("median"))
    calc = t.merge(y, on=["ym", "ts_code"], how="left", validate="many_to_one")
    assert calc[Y].notna().all()
    calc["ym"] = calc.ym.astype(int)
    keys = ["score", "policy", "ym"]
    z = r[(r.bps == 0) & (r.assumption == "median")].set_index(keys).sort_index()
    np.testing.assert_allclose(calc.groupby(keys)[Y].mean(), z.ret, atol=1e-12)
    trades = pd.read_parquet(ev / "ideal_trades_median_10bp.parquet")
    assert not (trades.buy * trades.sell).any()
    trades["ym"] = trades.ym.astype(int)
    costs = r[(r.bps == 10) & (r.assumption == "median")].set_index(keys).sort_index()
    ledger = trades.groupby(keys)[["buy", "sell", "end"]].sum()
    np.testing.assert_allclose(ledger.end + costs.cash, costs.nav)
    pre = costs.nav / (1 + costs.ret)
    np.testing.assert_allclose(
        (ledger.buy + ledger.sell) * 0.001 / pre, costs.cost, atol=1e-12
    )
    print(
        "Checks passed: membership, announcement dates, momentum, 216 ICs, 9 Ridge fits, 135 scenarios, trade totals."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    check(Path("runs") / parser.parse_args().run)
