"""Download a bounded, dated BaoStock snapshot for the D05 queue only."""

import argparse
import csv
import hashlib
import json
import socket
import time
from datetime import UTC, datetime
from pathlib import Path

import baostock as bs

FIELDS = "date,code,open,close,volume,tradestatus,adjustflag"
START, END = "2020-01-01", "2023-02-01"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("queue", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if not args.dest.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Use local .private folder")
    with args.queue.open(encoding="utf-8") as f:
        names = list(dict.fromkeys(row["ts_code"] for row in csv.DictReader(f)))
    if len(names) != 96:
        raise ValueError("Expected 96 codes in the registered queue")
    names.append("300114.SZ")  # Historical code for 302132.SZ
    args.dest.mkdir(parents=True, exist_ok=args.resume)
    meta = {
        "source": "baostock 0.9.4",
        "start": START,
        "end": END,
        "fields": FIELDS,
        "adjustflag": "1",
        "queries": {},
    }
    manifest = args.dest / "manifest.json"
    if args.resume:
        previous = json.loads(manifest.read_text(encoding="utf-8"))
        done = previous.pop("queries")
        if previous != {k: v for k, v in meta.items() if k != "queries"}:
            raise ValueError("Snapshot settings changed")
        for ticker, entry in done.items():
            path = args.dest / (ticker + ".csv")
            if (
                ticker not in names
                or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]
            ):
                raise ValueError(ticker)
        meta["queries"] = done
    socket.setdefaulttimeout(18)
    session = bs.login()
    if session.error_code != "0":
        raise RuntimeError(session.error_msg)
    try:
        for i, ticker in enumerate(names):
            if ticker in meta["queries"]:
                continue
            symbol, exchange = ticker.split(".")
            code = exchange.lower() + "." + symbol
            for attempt in range(4):
                result = bs.query_history_k_data_plus(
                    code,
                    FIELDS,
                    start_date=START,
                    end_date=END,
                    frequency="d",
                    adjustflag="1",
                )
                rows = []
                while result.error_code == "0" and result.next():
                    rows.append(result.get_row_data())
                if result.error_code == "0" and rows:
                    break
                time.sleep(2**attempt)
                bs.logout()
                if bs.login().error_code != "0":
                    raise RuntimeError("Login failed")
            else:
                raise RuntimeError((ticker, result.error_msg))
            if result.error_code != "0" or result.fields != FIELDS.split(","):
                raise RuntimeError((ticker, result.error_msg, result.fields))
            path = args.dest / (ticker + ".csv")
            with path.open("x", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(result.fields)
                writer.writerows(rows)
            meta["queries"][ticker] = {
                "rows": len(rows),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "utc": datetime.now(UTC).isoformat(),
            }
            (args.dest / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
            print(i + 1, ticker, len(rows), flush=True)
            time.sleep(0.16)
    finally:
        bs.logout()


if __name__ == "__main__":
    main()
