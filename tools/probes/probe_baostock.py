"""Bounded, read-only provider audit; this is not a strategy backtest.

Run in a disposable environment with baostock==0.9.4 and pandas==3.1.1.
Uses only the provider's anonymous public node, sequentially.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import socket
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import baostock as bs

ROOT = Path(__file__).resolve().parent
MAIN_CODES = [
    "sh.600000",
    "sz.000001",
    "sh.600519",
    "sz.000651",
    "sh.600030",
    "sz.000002",
    "sz.300750",
    "sh.688981",
]
EXIT_CODES = ["sz.300104", "sh.600005", "sh.600087", "sz.000013"]
DAILY_FIELDS = (
    "date,code,open,high,low,close,preclose,volume,amount,adjustflag,"
    "turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"
)


def now():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "samples" / "baostock")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = {
        "purpose": "provider availability and schema audit, not a research universe",
        "retrieved_at": now(),
        "provider": "BaoStock anonymous public node",
        "packages": {x: importlib.metadata.version(x) for x in ["baostock", "pandas"]},
        "convenience_sample_warning": "Selected for coverage diagnostics; do not use as an unbiased stock universe.",
        "queries": [],
    }
    socket.setdefaulttimeout(20)

    def checkpoint():
        (args.out / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def query(name, method, **params):
        t0 = time.monotonic()
        entry = {"name": name, "method": method, "params": params, "started_at": now()}
        try:
            result = getattr(bs, method)(**params)
            rows = []
            while result.error_code == "0" and result.next():
                rows.append(result.get_row_data())
            entry.update(
                error_code=result.error_code,
                error_msg=result.error_msg,
                fields=result.fields,
                row_count=len(rows),
            )
            if result.error_code == "0":
                path = args.out / (name + ".csv")
                with path.open("w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(result.fields)
                    writer.writerows(rows)
                entry.update(
                    file=path.name,
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    byte_size=path.stat().st_size,
                )
                for field in [
                    "date",
                    "statDate",
                    "pubDate",
                    "calendar_date",
                    "updateDate",
                    "dividOperateDate",
                ]:
                    if field in result.fields:
                        idx = result.fields.index(field)
                        values = [row[idx] for row in rows if row[idx]]
                        if values:
                            entry[field + "_range"] = [min(values), max(values)]
                if "peTTM" in result.fields:
                    idx = result.fields.index("peTTM")
                    valid = [float(row[idx]) for row in rows if row[idx]]
                    entry["pe_nonempty"] = len(valid)
                    entry["pe_positive"] = sum(x > 0 for x in valid)
                    entry["pe_nonpositive"] = sum(x <= 0 for x in valid)
                for field in ["tradestatus", "isST", "status", "type"]:
                    if field in result.fields:
                        idx = result.fields.index(field)
                        counts = {}
                        for row in rows:
                            counts[row[idx]] = counts.get(row[idx], 0) + 1
                        entry[field + "_counts"] = counts
        except (
            OSError,
            ValueError,
            IndexError,
            TypeError,
            AttributeError,
            csv.Error,
        ) as exc:
            entry.update(exception=type(exc).__name__, message=str(exc)[:300])
        entry["elapsed_seconds"] = round(time.monotonic() - t0, 3)
        manifest["queries"].append(entry)
        checkpoint()
        print(
            name,
            entry.get("error_code", entry.get("exception")),
            entry.get("row_count", "?"),
            flush=True,
        )
        time.sleep(0.12)
        return entry

    login = bs.login()
    manifest["login"] = {"error_code": login.error_code, "error_msg": login.error_msg}
    checkpoint()
    if login.error_code != "0":
        raise SystemExit(
            "Anonymous login failed; see manifest, no private credentials used."
        )
    try:
        query("stock_basic_all", "query_stock_basic")
        query(
            "calendar",
            "query_trade_dates",
            start_date="2014-01-01",
            end_date="2026-01-06",
        )
        for day in ["2015-01-05", "2020-01-02", "2025-12-31"]:
            query("universe_" + day, "query_all_stock", day=day)
        for code in MAIN_CODES + EXIT_CODES:
            start = "2014-01-01"
            end = "2026-01-06"
            if code == "sz.000013":
                start, end = "2002-01-01", "2005-12-31"
            if code == "sh.600087":
                start = "2013-01-01"
            query(
                "daily_" + code,
                "query_history_k_data_plus",
                code=code,
                fields=DAILY_FIELDS,
                start_date=start,
                end_date=end,
                frequency="d",
                adjustflag="3",
            )
        for code in ["sh.600519", "sz.000651", "sz.300104", "sh.600005"]:
            query(
                "adjusted_" + code,
                "query_history_k_data_plus",
                code=code,
                fields="date,code,open,high,low,close,adjustflag",
                start_date="2014-01-01",
                end_date="2026-01-06",
                frequency="d",
                adjustflag="2",
            )
        for code in MAIN_CODES:
            for year in range(2013, 2025):
                query(
                    "annual_" + code + "_" + str(year),
                    "query_profit_data",
                    code=code,
                    year=year,
                    quarter=4,
                )
        for code, years in [
            ("sz.300104", [2014, 2018, 2019]),
            ("sh.600005", [2014, 2015, 2016]),
            ("sh.600087", [2013, 2014]),
            ("sz.000013", [2003, 2004]),
        ]:
            for year in years:
                query(
                    "annual_" + code + "_" + str(year),
                    "query_profit_data",
                    code=code,
                    year=year,
                    quarter=4,
                )
        for code in ["sh.600519", "sz.000651", "sh.600000"]:
            query(
                "adjust_factors_" + code,
                "query_adjust_factor",
                code=code,
                start_date="2013-01-01",
                end_date="2026-01-06",
            )
        for code, year in [
            ("sh.600519", "2015"),
            ("sh.600519", "2025"),
            ("sz.000651", "2015"),
            ("sh.600000", "2016"),
        ]:
            query(
                "dividend_" + code + "_" + year,
                "query_dividend_data",
                code=code,
                year=year,
                yearType="operate",
            )
        for day in ["2015-01-05", "2020-01-02", "2025-12-31"]:
            query("industry_" + day, "query_stock_industry", code="sh.600519", date=day)
            query("hs300_" + day, "query_hs300_stocks", date=day)
    finally:
        bs.logout()
        manifest["finished_at"] = now()
        checkpoint()


if __name__ == "__main__":
    main()
