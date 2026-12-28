"""Evaluate saved predictions, verifying the four existing monthly paths."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from Code.forward_eval import paired, replay
from Code.forward_fit import KEY, Y, rank_ic
from tools.models.fit import BASE, panel
from tools.study.cross import MODELS, SETS


def evaluate(root):
    if not root.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private directory required")
    p = panel(BASE)
    v = p.loc[p.ym >= "202001", KEY + [Y]].reset_index(drop=True)
    pred = pd.concat(
        [pd.read_parquet(root / f"{y}.parquet") for y in range(2020, 2023)],
        ignore_index=True,
    )
    pd.testing.assert_frame_equal(v[KEY], pred[KEY])
    cols = [f"{m}_{k}" for m in MODELS for k in SETS]
    v[cols] = pred[cols]
    ic = rank_ic(v, cols)
    if not np.isfinite(ic).all(axis=None) or not np.isfinite(v[cols]).all(axis=None):
        raise ValueError("Invalid ranking")
    ref = Path("output/report/models")
    old = pd.read_csv(ref / "monthly.csv", dtype={"ym": str})
    trades = pd.read_csv(ref / "trades.csv", dtype={"ym": str}).query(
        "policy == 'standard' and bps == 10 and assumption == 'median'"
    )
    paths, totals, comparisons = [], [], []
    for m in MODELS:
        for k in SETS:
            c = f"{m}_{k}"
            path = replay(v, c)
            path["ic"] = ic[c]
            gross = []
            for ym, g in v.groupby("ym"):
                h = g.dropna(subset=[Y])
                np.testing.assert_allclose(
                    spearmanr(h[c], h[Y]).statistic, ic.at[ym, c], atol=1e-12, rtol=0
                )
                count = int(np.ceil(len(g) * 0.2))
                top = g.sort_values([c, "ts_code"], ascending=[False, True]).iloc[
                    :count
                ]
                gross.append(top[Y].fillna(g[Y].median()).mean())
            path["gross"] = gross
            if k == "B":
                for src, fields in [
                    (old[old.model == m], ["ic"]),
                    (trades[trades.score == m], ["ret", "turnover"]),
                ]:
                    pd.testing.assert_frame_equal(
                        path[fields], src.set_index("ym")[fields], rtol=0, atol=1e-10
                    )
            paths.append(path.assign(model=m, inputs=k).reset_index())
            nav = np.r_[1.0, path.nav.to_numpy()]
            totals.append(
                {
                    "model": m,
                    "inputs": k,
                    "ic": path.ic.mean(),
                    "turnover": path.turnover.mean(),
                    "gross_cagr": (1 + path.gross).prod() ** (1 / 3) - 1,
                    "net_cagr": nav[-1] ** (1 / 3) - 1,
                    "drawdown": (nav / np.maximum.accumulate(nav) - 1).min(),
                }
            )
    monthly = pd.concat(paths, ignore_index=True)
    for field in ["ic", "ret"]:
        a = monthly.pivot(index="ym", columns=["model", "inputs"], values=field)
        for m in MODELS:
            changes = {k: a[m, k] - a[m, "B"] for k in ("S", "P", "SP")}
            if m != "RIDGE3":
                changes["SP_vs_Ridge"] = changes["SP"] - (
                    a["RIDGE3", "SP"] - a["RIDGE3", "B"]
                )
            for name, d in changes.items():
                annual = d.groupby(d.index.str[:4]).mean().to_dict()
                comparisons.append(
                    dict(metric=field, model=m, contrast=name, **paired(d), **annual)
                )
    out = root / "public"
    out.mkdir()
    for name, df in [
        ("monthly", monthly),
        ("summary", pd.DataFrame(totals)),
        ("paired", pd.DataFrame(comparisons)),
    ]:
        df.to_csv(out / f"{name}.csv", index=False, float_format="%.12g")


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]))
