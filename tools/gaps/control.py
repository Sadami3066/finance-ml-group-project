"""Investigate over-threshold control pairs, using unadjusted opens for diagnosis only."""

import argparse
import time
from pathlib import Path

import baostock as bs
import pandas as pd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("controls", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    if not args.dest.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private outputs only")
    args.dest.mkdir(parents=True)
    pairs = pd.read_csv(args.controls)
    exceptions = pairs.loc[pairs.error_bp > 1].copy()
    if bs.login().error_code != "0":
        raise RuntimeError("Login failed")
    try:
        differences = []
        for i, row in enumerate(exceptions.itertuples()):
            code = row.entry_code
            result = bs.query_history_k_data_plus(
                code,
                "date,code,open,adjustflag",
                start_date=row.t_enter,
                end_date=row.t_exit,
                frequency="d",
                adjustflag="3",
            )
            if result.error_code != "0":
                raise RuntimeError(result.error_msg)
            d = result.get_data()
            if (
                d.date.iloc[0] != row.t_enter
                or d.date.iloc[-1] != row.t_exit
                or not d.code.eq(code).all()
                or not d.adjustflag.eq("3").all()
            ):
                raise ValueError(code)
            d.to_csv(args.dest / f"{i}.csv", index=False)
            differences.append(
                abs(
                    float(d.open.iloc[-1]) / float(d.open.iloc[0]) - 1 - row.ret_open_1m
                )
                * 10000
            )
            print(i, code, round(differences[-1], 4), flush=True)
            time.sleep(0.25)
        exceptions["raw_error_bp"] = differences
        exceptions.to_csv(args.dest / "exceptions.csv", index=False)
        print("Raw matches within 1 bp:", exceptions.raw_error_bp.le(1).sum())
    finally:
        bs.logout()


if __name__ == "__main__":
    main()
