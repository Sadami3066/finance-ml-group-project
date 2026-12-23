"""Post-hoc descriptive checks only. Never used to select candidates."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .dev2_fit import KEY, Y, source


def explain(fit, results, dest):
    dest.mkdir()
    p = source()
    for a, b in [("base", "short"), ("matched", "stale")]:
        scores = [pd.read_parquet(fit / k / "scores.parquet") for k in (a, b)]
        pd.testing.assert_frame_equal(scores[0][KEY], scores[1][KEY])
        if a == "matched":
            old = p[KEY + ["z_ep"]].copy()
            old.ym = (pd.PeriodIndex(old.ym, freq="M") + 1).strftime("%Y%m")
            check = scores[1].merge(old, on=KEY, how="left", validate="1:1")
            np.testing.assert_array_equal(check.EP, check.z_ep)
    v = pd.read_parquet(fit / "base/scores.parquet").merge(p, on=KEY, validate="1:1")
    monthly = pd.read_csv(results / "aggregate/monthly_ic.csv", dtype={"ym": str})
    main = monthly[monthly.scenario == "base"].set_index("ym")
    rows = []
    for ym, g in v.groupby("ym"):
        h = g.dropna(subset=[Y])
        rho = h[["EP", "RF1", "RF3", "z_roe", "z_mom", Y]].corr(method="spearman")
        np.testing.assert_allclose(
            rho.loc[["EP", "RF3"], Y],
            main.loc[ym, ["EP", "RF3"]].astype(float),
            atol=1e-10,
        )
        if h[["l1_code", "ln_mv"]].isna().any().any():
            raise ValueError("Missing risk controls")
        design = pd.get_dummies(h.l1_code, dtype=float)
        design["size"] = h.ln_mv
        ranks = h[["EP", "RF3", Y]].rank().to_numpy()
        coef = np.linalg.lstsq(design.to_numpy(), ranks, rcond=None)[0]
        partial = np.corrcoef(ranks - design.to_numpy() @ coef, rowvar=False)
        row = {
            "ym": ym,
            "ep": rho.EP[Y],
            "rf": rho.RF3[Y],
            "roe": rho.z_roe[Y],
            "mom": rho.z_mom[Y],
            "rf_roe_corr": rho.RF3.z_roe,
            "rf_mom_corr": rho.RF3.z_mom,
            "ep_rf1_corr": rho.EP.RF1,
            "ep_rf3_corr": rho.EP.RF3,
            "ep_partial": partial[0, 2],
            "rf_partial": partial[1, 2],
        }
        rows.append(row)
    d = pd.DataFrame(rows).set_index("ym")
    net = pd.read_csv(results / "aggregate/trades_base.csv", dtype={"ym": str})
    ret = net[net.policy == "standard"].pivot(index="ym", columns="score", values="ret")
    d["prior_positive"] = main.prior_ret > 0
    d["ep_ret"] = ret.EP
    d["rf_ret"] = ret.RF3
    d.to_csv(dest / "diagnostics.csv")
    for year, g in d.groupby(d.index.str[:4]):
        print(year, g.drop(columns=["prior_positive"]).mean().round(5).to_dict())
        print("Compounded", ((1 + g[["ep_ret", "rf_ret"]]).prod() - 1).to_dict())
        print(
            "RF-EP by prior positive",
            (g.rf - g.ep).groupby(g.prior_positive).agg(["size", "mean"]),
        )
    print("All", d.mean().round(5).to_dict())
    print("Prior groups net", (d.rf_ret - d.ep_ret).groupby(d.prior_positive).mean())
    print(
        "Prior nonpositive, omit best RF month",
        (d.rf - d.ep)[~d.prior_positive].sort_values().iloc[:-1].mean(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ["fit", "results", "dest"]:
        parser.add_argument(name, type=Path)
    with threadpool_limits(limits=1):
        explain(**vars(parser.parse_args()))
