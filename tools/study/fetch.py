"""Bounded quote audit. Resuming checks each completed response and its query."""

import argparse
import hashlib
import json
import socket
import time
from datetime import UTC, datetime
from pathlib import Path

import baostock as bs
import pandas as pd

START, END = "2015-11-01", "2023-02-01"
STRATA = ("sh.600", "sh.601", "sh.603", "sz.000", "sz.002", "sz.300")


def hashed(b):
    return hashlib.sha256(b).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    a = p.parse_args()
    if not a.out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private folder only")
    a.out.mkdir(parents=True, exist_ok=True)
    index = a.out / "manifest.json"
    meta = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    socket.setdefaulttimeout(40)

    def query(name, method, **params):
        dest = a.out / (name + ".csv")
        if name in meta:
            item = meta[name]
            if (item["method"], item["params"], item["sha256"]) != (
                method,
                params,
                hashed(dest.read_bytes()),
            ):
                raise ValueError(name)
            return pd.read_csv(dest, dtype=str)
        for attempt in range(4):
            result = getattr(bs, method)(**params)
            rows = []
            while result.error_code == "0" and result.next():
                rows.append(result.get_row_data())
            if result.error_code == "0" and result.fields and rows:
                break
            time.sleep(2**attempt)
            bs.logout()
            if bs.login().error_code != "0":
                raise RuntimeError("Login failed")
        else:
            raise RuntimeError(name)
        d = pd.DataFrame(rows, columns=result.fields)
        d.to_csv(dest, mode="x", index=False)
        meta[name] = {
            "method": method,
            "params": params,
            "rows": len(d),
            "sha256": hashed(dest.read_bytes()),
            "utc": datetime.now(UTC).isoformat(),
        }
        index.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(len(meta), name, len(d), flush=True)
        time.sleep(0.15)
        return d

    auth = bs.login()
    if auth.error_code != "0":
        raise RuntimeError(auth.error_code, auth.error_msg)
    try:
        pool = query("roster", "query_all_stock", day="2016-01-29")
        query("calendar", "query_trade_dates", start_date=START, end_date=END)
        codes = []
        for prefix in STRATA:
            group = pool.code.loc[pool.code.str.startswith(prefix)]
            codes.extend(
                sorted(set(group), key=lambda c: hashed(("42:" + c).encode()))[:10]
            )
        if len(set(codes)) != 60:
            raise ValueError("Thin stratum")
        sample = a.out / "sample.txt"
        if sample.exists() and sample.read_text(encoding="utf-8").splitlines() != codes:
            raise ValueError("Sample changed")
        if not sample.exists():
            sample.write_text("\n".join(codes) + "\n", encoding="utf-8")
        for code in codes:
            query(
                code,
                "query_history_k_data_plus",
                code=code,
                fields="date,code,open,close,volume,amount,turn,tradestatus,adjustflag",
                start_date=START,
                end_date=END,
                frequency="d",
                adjustflag="1",
            )
    finally:
        bs.logout()


if __name__ == "__main__":
    main()
