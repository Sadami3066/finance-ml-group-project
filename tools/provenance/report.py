"""ROE metadata counts, public contrasts and joint halt sensitivity."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_eval import paired
from Code.forward_fit import KEY, source
from Code.panel import financials
from tools.gaps.audit import audit, replay
from tools.provenance.refit import repair


def annual(v, out):
    a = financials().sort_values(["ts_code", "fiscal"])
    a["next_date"] = a.groupby("ts_code").published.shift(-1)
    a["next_year"] = a.groupby("ts_code").fiscal.shift(-1).dt.year
    keys = ["ts_code", "fiscal"]
    d = v.merge(
        a[keys + ["published", "updated", "roe", "next_date", "next_year"]],
        on=keys + ["published", "updated", "roe"],
        validate="m:1",
        how="left",
        indicator=True,
    )
    if (
        not d["_merge"].eq("both").all()
        or not d.published.lt(d.t_signal).all()
        or not (d.t_signal - d.published).dt.days.between(1, 550).all()
    ):
        raise ValueError("Check source and timing")
    d["year"] = d.fiscal.dt.year
    d["next_available"] = d.next_year.eq(d.year + 1)
    d["same_as_next"] = d.next_available & d.updated.eq(d.next_date)
    d["late_update"] = d.updated.ge(d.t_signal)
    d["issue"] = d.ts_code.eq("002871.SZ") & d.year.isin([2019, 2020])
    d["verified"] = d.ts_code.eq("000001.SZ") & d.year.isin([2018, 2019, 2020])
    d["unverified"] = ~(d.issue | d.verified)
    d["first"] = ~d.duplicated(keys)
    d["report_unchecked"] = d["first"] & d.unverified
    d[
        keys
        + [
            "published",
            "updated",
            "next_date",
            "next_available",
            "same_as_next",
            "issue",
            "verified",
            "unverified",
            "ym",
        ]
    ].to_csv(out / "vintages.csv", index=False)
    stats = d.groupby("year").agg(
        rows=("ym", "size"),
        reports=("first", "sum"),
        updated_on_or_after=("late_update", "sum"),
        next_available=("next_available", "sum"),
        same_as_next=("same_as_next", "sum"),
        original_match=("verified", "sum"),
        corrected=("issue", "sum"),
        unverified=("unverified", "sum"),
        unchecked_reports=("report_unchecked", "sum"),
    )
    stats.to_csv(out / "roe.csv")
    print(stats.to_string(), stats.sum())


def main():
    parser = argparse.ArgumentParser()
    for arg in ["fit", "queue", "quotes", "out"]:
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    out = args.out
    if not out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private outputs only")
    out.mkdir(parents=True)
    p = source()
    revised = repair(p)
    expected = revised[revised.roe.ne(p.roe)]
    pd.testing.assert_frame_equal(
        expected, pd.read_parquet(args.fit / "changed.parquet")
    )
    v = p[p.ym >= "202001"]
    annual(v, out)
    revised.to_parquet(out / "features.parquet", index=False)
    root = args.fit / "eval"
    stats = root / "aggregate"
    base = Path("output/tables")
    for name, cols in [
        ("folds", ["year", "ridge", "forest"]),
        ("monthly_ic", ["ym", "EP", "size", "count"]),
    ]:
        pd.testing.assert_frame_equal(
            *[pd.read_csv(folder / (name + ".csv"))[cols] for folder in [base, stats]]
        )
    nodes, _ = audit(v, args.queue, args.quotes, out)
    targets = pd.read_parquet(root / "base/ideal_targets.parquet")
    ledger = replay(v, nodes, targets, out, stats / "trades_base.csv")
    rows = []
    for label, path in [("original", base), ("corrected", stats)]:
        contrasts = pd.read_csv(path / "paired.csv")
        rows.append(contrasts.assign(scenario=label))
    halt = ledger[ledger["mode"] == "halt"]
    r = halt.pivot(index="ym", columns=["score", "policy"], values="ret")
    rf = r["RF3", "standard"]
    rows.append(
        pd.DataFrame(
            [
                dict(pair=pair, scenario="corrected_halt", **paired(series))
                for pair, series in [
                    ("P3", rf - r["RIDGE3", "standard"]),
                    ("P4", r["RF3", "buffer"] - rf),
                ]
            ]
        )
    )
    deltas = pd.concat(rows, ignore_index=True)
    deltas.to_csv(out / "contrasts.csv", float_format="%.12g", index=False)
    print(deltas[["scenario", "pair", "mean", "low", "high"]].to_string(index=False))
    old = pd.read_parquet("runs/dev2main01/base/ideal_targets.parquet")
    changes = targets.merge(
        old, on=KEY + ["score", "policy"], how="outer", indicator=True, validate="1:1"
    )
    paths = []
    for (score, policy), g in changes.groupby(["score", "policy"]):
        if (g._merge == "left_only").sum() != (g._merge == "right_only").sum():
            raise ValueError("Portfolio size changed")
        h = halt[(halt.score == score) & (halt.policy == policy)]
        paths.append(
            {
                "score": score,
                "policy": policy,
                "changed_slots": g._merge.eq("left_only").sum(),
                "changed_months": g.loc[g._merge.ne("both"), "ym"].nunique(),
                "corrected_halt_cagr": h.nav.iloc[-1] ** (1 / 3) - 1,
                "corrected_halt_turnover": h.turnover.mean(),
                "terminal_frozen": h.frozen_end.iloc[-1],
            }
        )
    frame = pd.DataFrame(paths)
    if not np.isfinite(frame.select_dtypes("number")).all(axis=None):
        raise ValueError("Missing path")
    frame.to_csv(out / "paths.csv", index=False, float_format="%.12g")
    print(frame.to_string(index=False))


if __name__ == "__main__":
    main()
