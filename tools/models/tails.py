"""Post-hoc attribution of the selected quintile, never used for tuning."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_eval import paired
from Code.forward_fit import KEY, Y
from tools.models.evaluate import MODELS, dump
from tools.models.fit import BASE, panel


def outcomes(v):
    by = v.groupby("ym")[Y]
    k = np.ceil(by.transform("count") / 5)
    good = by.rank(method="average", ascending=False).le(k)
    bad = by.rank(method="average", ascending=True).le(k)
    if (good & bad).any():
        raise ValueError("Overlapping tails")
    # Missing outcomes are excluded after selecting the monthly target.
    return pd.Series(
        np.select([good, bad], ["high", "low"], default="middle"), index=v.index
    ).where(v[Y].notna())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--root", type=Path, default=BASE)
    args = parser.parse_args()
    if not args.out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private output")
    args.out.mkdir(parents=True)
    p = panel(args.root)
    v = p.loc[p.ym >= "202001", KEY + [Y]].copy()
    v["outcome"] = outcomes(v)
    book = pd.read_parquet(args.run / "targets.parquet")
    selected = book[book.policy.eq("standard")].merge(
        v, on=KEY, how="left", validate="m:1", indicator=True
    )
    if not selected._merge.eq("both").all():
        raise ValueError("Unmatched holding")
    keys = ["score", "ym"]
    observed = selected.dropna(subset=[Y])
    bucket = observed.groupby(keys + ["outcome"])[Y]
    count = observed.groupby(keys).size()
    fractions = bucket.size().unstack(fill_value=0).div(count, axis=0)
    contrib = bucket.sum().unstack(fill_value=0).div(count, axis=0)
    cmp = (
        pd.read_csv(args.run / "public/monthly.csv", dtype={"ym": str})
        .rename(columns={"model": "score"})
        .set_index(keys)
        .sort_index()
    )
    np.testing.assert_allclose(contrib.sum(axis=1), cmp.q5, rtol=0, atol=1e-12)
    np.testing.assert_allclose(fractions.high, cmp.hit_rate, rtol=0, atol=1e-12)
    np.testing.assert_array_equal(count, cmp.top_known)
    np.testing.assert_allclose(fractions.sum(axis=1), 1)
    tab = fractions.join(contrib.add_suffix("_contribution")).reset_index()
    totals = (
        tab.drop(columns="ym").groupby("score").mean().assign(year="all").reset_index()
    )
    yearly = (
        tab.assign(year=tab.ym.str[:4])
        .drop(columns="ym")
        .groupby(["score", "year"])
        .mean()
        .reset_index()
    )
    dump(pd.concat([totals, yearly]), args.out, "tails")
    fields = []
    for field in [
        "high",
        "low",
        "middle",
        "high_contribution",
        "low_contribution",
        "middle_contribution",
    ]:
        x = tab.pivot(index="ym", columns="score", values=field)
        if set(x.columns) != set(MODELS):
            raise ValueError(field)
        fields.append(dict(field=field, **paired(x.LAMBDA - x.GB)))
    dump(pd.DataFrame(fields), args.out, "tail_pairs")
    print(totals.round(6).to_string(index=False))
    print(yearly[yearly.score.isin(["LAMBDA", "GB"])].round(6).to_string(index=False))
    print(pd.DataFrame(fields).round(6).to_string(index=False))


if __name__ == "__main__":
    main()
