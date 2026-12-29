"""Check classroom labels against the independently collected diagnostic snapshots."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

DEFAULT = Path("tools/probes/samples/baostock")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, default=DEFAULT)
    parser.add_argument("--run", type=Path, default=Path("runs/baseline"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    hashes = {
        q["file"]: q["sha256"]
        for q in json.loads((args.samples / "manifest.json").read_text(encoding="utf-8"))["queries"]
        if "file" in q
    }

    def load(name):
        f = args.samples / name
        if hashlib.sha256(f.read_bytes()).hexdigest() != hashes[name]:
            raise ValueError("Unexpected content: " + name)
        return pd.read_csv(f)

    d = pd.read_parquet(
        args.run / "development.parquet",
        filters=[("ym", ">=", "201501"), ("ym", "<=", "202212")],
    )
    keys = ["ym", "t_signal", "t_enter", "t_exit"]
    cal = d[keys].drop_duplicates().sort_values("ym")
    dates = load("calendar.csv")
    dates = pd.to_datetime(dates[dates.is_trading_day == 1].calendar_date)
    days = dates.groupby(dates.dt.to_period("M")).agg(["first", "last"])
    m = pd.PeriodIndex(cal.ym, freq="M")
    if len(cal) != 96 or len(m.unique()) != 96:
        raise ValueError("Incomplete development calendar")
    date_ok = (
        cal.t_signal.eq(days.loc[m, "last"].values)
        & cal.t_enter.eq(days.loc[m + 1, "first"].values)
        & cal.t_exit.eq(days.loc[m + 2, "first"].values)
    )
    if not date_ok.all():
        raise ValueError("Exchange calendar mismatch")
    results = []
    rows = []
    for name in sorted(hashes):
        if not name.startswith("adjusted_"):
            continue
        code = name[9:-4]
        ticker = code[3:] + "." + code[:2].upper()
        adj = load(name)
        raw = load("daily_" + code + ".csv")
        if not (
            adj.adjustflag.eq(2).all()
            and raw.adjustflag.eq(3).all()
            and adj.code.eq(code).all()
            and raw.code.eq(code).all()
        ):
            raise ValueError("Wrong security or adjustment")
        prices = adj.merge(
            raw[["date", "tradestatus", "volume"]], on="date", validate="one_to_one"
        )
        ok = (prices.tradestatus == 1) & (prices.volume > 0) & (prices.open > 0)
        px = prices[ok].set_index("date").open
        g = d[d.ts_code == ticker][keys + ["ts_code", "ret_open_1m", "common"]].copy()
        for c in ["t_enter", "t_exit"]:
            g[c + "_price"] = g[c].dt.strftime("%Y-%m-%d").map(px).astype(float)
        g["external_return"] = g.t_exit_price / g.t_enter_price - 1
        g["abs_diff"] = (g.external_return - g.ret_open_1m).abs()
        rows.append(g)
        results.append(
            {
                "ticker": ticker,
                "course_rows": len(g),
                "paired": int(g.abs_diff.count()),
                "within_1bp": int(g.abs_diff.le(0.0001).sum()),
            }
        )
    frame = pd.concat(rows, ignore_index=True)
    if not frame.abs_diff.count():
        raise ValueError("No matched observations")
    args.out.mkdir(parents=True, exist_ok=False)
    frame.to_csv(args.out / "pairs.csv", index=False)
    summary = {
        "matched_calendars": int(date_ok.sum()),
        "sample": results,
        "paired": int(frame.abs_diff.count()),
        "within_1bp": int(frame.abs_diff.le(0.0001).sum()),
        "median_abs_diff_bp": float(frame.abs_diff.median() * 1e4),
        "max_abs_diff_bp": float(frame.abs_diff.max() * 1e4),
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
