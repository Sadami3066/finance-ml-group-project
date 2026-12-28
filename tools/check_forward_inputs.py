"""Cross-check 20-day aggregates against the archived development quotes."""

from pathlib import Path

import numpy as np
import pandas as pd


def check(path):
    root = Path(".private/study/daily")
    cal = pd.read_csv(root / "calendar.csv", parse_dates=["calendar_date"])
    days = pd.DatetimeIndex(cal.loc[cal.is_trading_day == 1, "calendar_date"])
    p = pd.read_parquet(path)
    p = p[p.ym <= "202212"]
    records = []
    for f in sorted(root.glob("s[hz].*.csv")):
        market, code = f.stem.split(".")
        daily = pd.read_csv(f, parse_dates=["date"]).set_index("date").reindex(days)
        ok = (daily.tradestatus == 1) & (daily.amount > 0) & (daily.turn > 0)
        means = daily[["amount", "turn"]].where(ok).rolling(20, min_periods=15).mean()
        rows = p[p.ts_code == code + "." + market.upper()].set_index("t_signal")
        z = rows.join(means).dropna(subset=["amount", "turn", "amount20", "turn20"])
        records.append(
            z.assign(
                amount_err=np.abs(np.exp(z.amount20) / z.amount - 1),
                turn_err=np.abs(z.turn20 - z.turn),
            )
        )
    z = pd.concat(records)
    print("Matched", len(z), "stock months", z.ts_code.nunique(), "codes")
    print(z[["amount_err", "turn_err"]].quantile([0.5, 0.9, 0.99, 1]))
    print(
        "Within 1% relative amount and 0.01 percentage point turn",
        ((z.amount_err <= 0.01) & (z.turn_err <= 0.01)).sum(),
    )


if __name__ == "__main__":
    import sys

    check(sys.argv[1])
