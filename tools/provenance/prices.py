"""Reconcile old exceptions and a separate date-fixed stratified cohort."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_fit import KEY, Y, source
from Code.panel import base


def dates(calendar):
    days = pd.to_datetime(calendar.loc[calendar.is_trading_day.eq(1), "calendar_date"])
    if days.duplicated().any() or not days.is_monotonic_increasing:
        raise ValueError("Trading calendar")
    m = days.groupby(days.dt.strftime("%Y%m")).agg(["first", "last"])
    cal = pd.DataFrame(
        {
            "t_signal": m["last"],
            "t_enter": m["first"].shift(-1),
            "t_exit": m["first"].shift(-2),
        }
    ).iloc[:-2]
    if cal.index.tolist() != pd.period_range("2020-01", "2022-12", freq="M").strftime(
        "%Y%m"
    ).tolist() or cal.t_exit.iloc[-1] != pd.Timestamp("20230201"):
        raise ValueError("Unexpected sample")
    return cal.rename_axis("ym").reset_index()


def classify(enter, exit_, raw, adjusted, course, factors):
    events = factors[
        (factors.dividOperateDate > enter) & (factors.dividOperateDate <= exit_)
    ]
    ratio = adjusted / raw
    if pd.isna(raw) or pd.isna(adjusted) or pd.isna(course):
        return "unpaired"
    if abs(adjusted - course) <= 0.0001:
        return "within"
    if len(events) == 0 and abs(ratio - 1) < 1e-8:
        return "no_factor_change"
    if len(events) and abs(raw - course) < 1e-9:
        return "raw_matches"
    return "other_factor" if len(events) else "unexplained"


def inspect_sample(code, raw, adj, cal):
    cols = ["date", "code", "volume", "tradestatus", "isST"]
    pd.testing.assert_frame_equal(raw[cols], adj[cols])
    if (
        not raw.code.eq(code).all()
        or not raw.adjustflag.eq(3).all()
        or not adj.adjustflag.eq(1).all()
        or raw.date.duplicated().any()
    ):
        raise ValueError(code)
    ok = raw.volume.gt(0) & raw.tradestatus.eq(1) & raw.open.gt(0) & adj.open.gt(0)
    prices = pd.DataFrame(
        {
            "date": pd.to_datetime(raw.date),
            "raw": raw.open.where(ok),
            "adjusted": adj.open.where(ok),
            "state": np.select(
                [ok, raw.tradestatus.eq(0)], ["open", "halt"], default="unknown"
            ),
        }
    ).set_index("date")
    g = cal.copy()
    g["ts_code"] = code[3:] + "." + code[:2].upper()
    for side in ["enter", "exit"]:
        g = g.join(prices.add_prefix(side + "_"), on="t_" + side, validate="m:1")
    for field in ["raw", "adjusted"]:
        g[field] = g["exit_" + field] / g["enter_" + field]
    return g


def run(quotes, gaps, out):
    meta = json.loads((quotes / "manifest.json").read_text(encoding="utf-8"))

    def read(name):
        f = quotes / (name + ".csv")
        if hashlib.sha256(f.read_bytes()).hexdigest() != meta[name]["sha256"]:
            raise ValueError(f)
        return pd.read_csv(f)

    roster = read("roster")
    codes = (quotes / "sample.txt").read_text(encoding="utf-8").splitlines()
    if len(set(codes)) != 30 or not set(codes) <= set(roster.code):
        raise ValueError("Historical membership")
    cal = dates(read("calendar"))
    d = base().query("ym>='202001'")
    calendar_keys = ["ym", "t_signal", "t_enter", "t_exit"]
    pd.testing.assert_frame_equal(
        cal,
        d[calendar_keys].drop_duplicates().sort_values("ym").reset_index(drop=True),
        check_dtype=False,
    )

    def factor(code):
        f = read("factor_" + code)
        if not f.code.eq(code).all() or f.dividOperateDate.duplicated().any():
            raise ValueError("Factor identity")
        f["dividOperateDate"] = pd.to_datetime(f.dividOperateDate)
        return f

    exc = pd.read_csv(
        gaps / "control/exceptions.csv", parse_dates=["t_enter", "t_exit"]
    )
    if len(exc) != 34 or exc.duplicated(KEY).any():
        raise ValueError("Check original exception list")
    for i, x in enumerate(exc.itertuples()):
        raw = pd.read_csv(gaps / "control" / f"{i}.csv", parse_dates=["date"])
        if (
            not raw.code.eq(x.entry_code).all()
            or not raw.adjustflag.eq(3).all()
            or raw.date.iloc[0] != x.t_enter
            or raw.date.iloc[-1] != x.t_exit
        ):
            raise ValueError("Unadjusted endpoint mismatch")
        r = raw.open.iloc[-1] / raw.open.iloc[0]
        a = x.exit_open / x.entry_open
        f = factor(x.entry_code)
        exc.loc[i, "reason"] = classify(x.t_enter, x.t_exit, r, a, 1 + x.ret_open_1m, f)
        exc.loc[i, "implied_adjustment"] = (1 + x.ret_open_1m) / r
        exc.loc[i, "provider_adjustment"] = a / r
        for date, px in [(x.t_enter, x.entry_open), (x.t_exit, x.exit_open)]:
            prior = f.loc[f.dividOperateDate <= date]
            if not prior.empty:
                np.testing.assert_allclose(
                    px,
                    raw.loc[raw.date == date, "open"].item()
                    * prior.backAdjustFactor.iloc[-1],
                    rtol=1e-8,
                )
    exc.to_csv(out / "old.csv", index=False)
    print("Old", exc.groupby("reason").error_bp.agg(["size", "max"]))
    p = source().query("ym>='202001'")
    cohort = []
    for code in codes:
        g = inspect_sample(code, read("3_" + code), read("1_" + code), cal)
        g = g.merge(d[KEY + [Y]], on=KEY, how="left", validate="1:1", indicator=True)
        g["course"] = g["_merge"].eq("both")
        g["common"] = g.set_index(KEY).index.isin(p.set_index(KEY).index)
        f = factor(code)
        g["stratum"] = code[:6]
        g["reason"] = [
            classify(x.t_enter, x.t_exit, x.raw, x.adjusted, 1 + x.ret_open_1m, f)
            for x in g.itertuples()
        ]
        g["error_bp"] = (g.adjusted - 1 - g[Y]).abs() * 10000
        cohort.append(g)
    panel = pd.concat(cohort, ignore_index=True)
    panel["paired"] = panel.error_bp.notna()
    panel["valid"] = panel.adjusted.notna()
    panel["observed"] = panel[Y].notna()
    panel["over"] = panel.error_bp.gt(1)
    panel["both_common"] = panel.paired & panel.common
    panel["over_common"] = panel.over & panel.common
    panel.to_csv(out / "cohort.csv", index=False)
    summary = panel.groupby("stratum").agg(
        tickers=("ts_code", "nunique"),
        slots=("ym", "size"),
        course=("course", "sum"),
        valid=("valid", "sum"),
        observed=("observed", "sum"),
        paired=("paired", "sum"),
        over=("over", "sum"),
        common=("common", "sum"),
        both_common=("both_common", "sum"),
        over_common=("over_common", "sum"),
    )
    summary.to_csv(out / "sample.csv")
    print(summary.to_string(), summary.sum())
    print(
        "cohort",
        panel.groupby("reason").error_bp.agg(["size", "max"]),
        "zero pairs",
        (panel.groupby("ts_code").paired.sum() == 0).sum(),
    )
    print(panel.groupby(["course", "observed", "valid"]).size())
    print(
        panel[panel.over][KEY + ["error_bp", "reason"]].head(20).to_string(index=False)
    )
    print("overlap", len(set(exc.ts_code) & set(panel.ts_code)))
    print("all", d.ts_code.nunique(), len(d), p.ts_code.nunique(), len(p))
    pd.concat(
        [
            exc[["reason", "error_bp"]].assign(group="exceptions"),
            panel[["reason", "error_bp"]].assign(group="sample"),
        ]
    ).groupby(["group", "reason"]).error_bp.agg(["size", "max"]).to_csv(
        out / "differences.csv", float_format="%.8g"
    )
    coverage = d[KEY].copy()
    coverage["common"] = d.set_index(KEY).index.isin(p.set_index(KEY).index)
    coverage["in_sample"] = coverage.ts_code.isin(panel.ts_code)
    coverage.to_csv(out / "coverage.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ["quotes", "gaps", "out"]:
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    if not args.out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private outputs only")
    args.out.mkdir(parents=True)
    run(args.quotes, args.gaps, args.out)
