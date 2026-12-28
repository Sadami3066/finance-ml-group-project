"""Post-hoc gross-return decomposition using the same pool quintiles for all books."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_fit import KEY, Y
from tools.models.evaluate import dump
from tools.models.fit import BASE, panel
from tools.study.cross import MODELS


def exposures(g, score):
    ranked = g.sort_values([score, "ts_code"], ascending=[False, True])
    top = ranked.iloc[: int(np.ceil(len(g) / 5))]
    z = (
        top.groupby("bucket")
        .realized.agg(["size", "sum"])
        .reindex(range(1, 6), fill_value=0)
    )
    return z["size"] / len(top), z["sum"] / len(top)


def run(root, dest):
    if not all(
        p.resolve().is_relative_to(Path(".private").resolve()) for p in [root, dest]
    ):
        raise ValueError("Private directories required")
    p = panel(BASE)
    v = p[p.ym >= "202001"].reset_index(drop=True)
    pred = pd.concat(
        [pd.read_parquet(root / f"{y}.parquet") for y in range(2020, 2023)],
        ignore_index=True,
    )
    pd.testing.assert_frame_equal(v[KEY], pred[KEY])
    cols = [m + "_" + k for m in MODELS for k in ["SP", "size"]]
    v[cols] = pred[cols]
    rows = []
    for ym, g in v.groupby("ym"):
        g = g.sort_values(["total_mv", "ts_code"]).copy()
        g["bucket"] = 1 + 5 * np.arange(len(g)) // len(g)
        g["realized"] = g[Y].fillna(g[Y].median())
        bench = g.groupby("bucket").realized.mean()
        ep, ep_ret = exposures(g, "z_ep")
        for m in MODELS:
            a, r = exposures(g, m + "_SP")
            b, s = exposures(g, m + "_size")
            allocation = (a - b) * bench
            within = (r - a * bench) - (s - b * bench)
            np.testing.assert_allclose(
                (allocation + within).sum(), r.sum() - s.sum(), atol=1e-12
            )
            rows.append(
                pd.DataFrame(
                    {
                        "ym": ym,
                        "model": m,
                        "full": a,
                        "without": b,
                        "ep": ep,
                        "pool_return": bench,
                        "full_contribution": r,
                        "without_contribution": s,
                        "ep_contribution": ep_ret,
                        "allocation": allocation,
                        "within": within,
                    }
                ).reset_index()
            )
    frame = pd.concat(rows, ignore_index=True)
    gross = frame.groupby(["ym", "model"]).full_contribution.sum()
    old = (
        pd.read_csv("output/report/cross/monthly.csv", dtype={"ym": str})
        .query("inputs=='SP'")
        .set_index(["ym", "model"])
        .gross.sort_index()
    )
    np.testing.assert_allclose(gross.reindex(old.index), old, atol=1e-10, rtol=0)
    dest.mkdir(parents=True)
    dump(frame, dest, "size_monthly")
    dump(
        frame.drop(columns="ym").groupby(["model", "bucket"]).mean().reset_index(),
        dest,
        "size_summary",
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
