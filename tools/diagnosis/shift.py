"""Distinguish fixed forecasts, expanding training, and changing settings."""

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from Code.forward_fit import FORESTS, KEY, RIDGES, X, Y, choose, fold, forest, rank_ic
from tools.diagnosis.common import ROOT, B, load
from tools.models.evaluate import dump


def candidates(ic):
    rows = []
    for kind, options in [("ridge", RIDGES), ("forest", FORESTS)]:
        if len(ic) != 36:
            raise ValueError("Incomplete validation")
        winner = choose(ic, options)
        for col in options:
            row = ic[col]
            rows.append(
                dict(
                    kind=kind,
                    setting=col,
                    mean=row.mean(),
                    months=row.count(),
                    proposed=col == winner,
                    **{
                        str(y): row[row.index.str.startswith(str(y))].mean()
                        for y in range(2020, 2023)
                    },
                )
            )
    return pd.DataFrame(rows)


def main():
    dest, p, v = load()
    grid = (
        pd.read_parquet(B / "grid.parquet")
        .query("ym >= '202001'")
        .reset_index(drop=True)
    )
    assert grid[KEY].equals(v[KEY])
    cols = [*RIDGES, *FORESTS]
    ic = rank_ic(pd.concat([v[["ym", Y]], grid[cols]], axis=1), cols)
    ref = pd.read_csv(ROOT / "models/candidates.csv", dtype={"ym": str}).set_index("ym")
    np.testing.assert_allclose(ic, ref.loc[ic.index, cols], atol=1e-11)
    dump(candidates(ic), dest, "candidates")
    folds = pd.read_csv(B / "folds.csv").set_index("year")
    first = folds.loc[2020]
    tr, _, w = fold(p, 2020)
    v["rf_fixed"] = forest(first.forest, tr, v, w, X)[0]
    v["ridge_fixed"] = (
        Ridge(alpha=RIDGES[first.ridge])
        .fit(tr[X], tr[Y], sample_weight=w)
        .predict(v[X])
    )
    v["rf_updated"] = grid[first.forest]
    v["ridge_updated"] = grid[first.ridge]
    same = v.ym.str.startswith("2020")
    np.testing.assert_allclose(
        v.loc[same, ["rf_fixed", "ridge_fixed"]],
        v.loc[same, ["RF3", "RIDGE3"]],
        atol=1e-12,
    )
    rows = []
    for year in range(2020, 2023):
        train, va, w = fold(p, year)
        assert train.t_exit.max() < va.t_signal.min()
        np.testing.assert_allclose(w.groupby(train.ym).sum(), 1 / train.ym.nunique())
        m = Ridge(alpha=RIDGES[folds.loc[year, "ridge"]]).fit(
            train[X], train[Y], sample_weight=w
        )
        q = v[v.ym.str.startswith(str(year))]
        np.testing.assert_allclose(m.predict(q[X]), q.RIDGE3, atol=1e-12)
        for ym, g in q.dropna(subset=[Y]).groupby("ym"):
            contrib = g[X].apply(lambda a, y=g[Y]: a.cov(y)).to_numpy() * m.coef_
            np.testing.assert_allclose(contrib.sum(), g.RIDGE3.cov(g[Y]), atol=1e-14)
            rows.append(
                dict(
                    ym=ym,
                    **dict(zip(X, m.coef_, strict=True)),
                    **dict(zip(["cov_ep", "cov_roe", "cov_mom"], contrib, strict=True)),
                )
            )
    metrics = [
        *X,
        "RIDGE3",
        "RF3",
        "GB",
        "LAMBDA",
        "ridge_fixed",
        "rf_fixed",
        "ridge_updated",
        "rf_updated",
    ]
    monthly = rank_ic(v, metrics)
    annual = monthly.groupby(monthly.index.str[:4]).mean().rename_axis("year")
    dump(monthly.reset_index(), dest, "signals")
    dump(annual.reset_index(), dest, "years")
    dump(pd.DataFrame(rows), dest, "attribution")
    print(annual.round(5).to_string())
    print(
        pd.DataFrame(rows)
        .groupby(lambda i: i // 12)
        .mean(numeric_only=True)
        .to_string()
    )


if __name__ == "__main__":
    main()
