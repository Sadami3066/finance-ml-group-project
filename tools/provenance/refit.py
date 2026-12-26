"""Controlled ROE vintage sensitivity on the locked development inputs."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from Code.forward_eval import evaluate
from Code.forward_fit import estimate, source


def normalize(roe, month):
    groups = roe.groupby(month)
    trimmed = roe.clip(
        groups.transform("quantile", q=0.01), groups.transform("quantile", q=0.99)
    )
    g = trimmed.groupby(month)
    return (trimmed - g.transform("mean")) / g.transform("std", ddof=0)


def repair(p):
    p = p.copy()
    np.testing.assert_allclose(normalize(p.roe, p.ym), p.z_roe, rtol=0, atol=1e-12)
    for year, published, old, revised in [
        (2019, "2020-04-28", 0.0826, 0.0844),
        (2020, "2021-04-29", 0.085, 0.0889),
    ]:
        mask = p.ts_code.eq("002871.SZ") & p.fiscal.dt.year.eq(year)
        rows = p[mask]
        if (
            len(rows) != 12
            or not rows.published.eq(pd.Timestamp(published)).all()
            or not rows.updated.eq(pd.Timestamp("2023-01-17")).all()
            or not rows.t_signal.lt(rows.updated).all()
            or not rows.t_signal.gt(rows.published).all()
        ):
            raise ValueError("Recheck matched vintage")
        np.testing.assert_allclose(rows.roe, revised, rtol=0, atol=1e-12)
        p.loc[mask, "roe"] = old
    p["z_roe"] = normalize(p.roe, p.ym)
    return p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    out = args.out
    if not out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Local outputs only")
    out.mkdir(parents=True)
    original = source()
    p = repair(original)
    edited = p.roe.ne(original.roe)
    if edited.sum() != 24 or p.ym[edited].min() != "202004":
        raise ValueError("Unexpected scope")
    p.loc[edited].to_parquet(out / "changed.parquet")
    with threadpool_limits(limits=1):
        estimate(p, out, args.workers, first_changed_month="202004")
    # evaluate reads only the unchanged keys and realised returns from source().
    evaluate(out, out / "eval")
    for f in ["paired", "folds"]:
        print(pd.read_csv(out / "eval/aggregate" / (f + ".csv")).to_string(index=False))


if __name__ == "__main__":
    main()
