"""Triangulate the flagged months using only dated Tencent daily bars."""

import argparse
import hashlib
import json
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd


def get(out, code, start, end, mode):
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={code},day,{start},{end},60,{mode}"
    path = out / f"{code}-{start}-{mode or 'raw'}.json"
    if not path.exists():
        for attempt in range(3):
            time.sleep(0.40 + attempt)
            try:
                with urllib.request.urlopen(url, timeout=15) as resp:
                    data = resp.read()
                stock = json.loads(data)["data"][code]
                bars = stock[mode + "day"]
                prices = {r[0]: float(r[1]) for r in bars}
                if (
                    len(prices) != len(bars)
                    or min(prices) != start
                    or max(prices) != end
                ):
                    raise ValueError("Unexpected endpoints")
                with path.open("x", encoding="utf-8") as f:
                    json.dump(
                        {
                            "url": url,
                            "utc": datetime.now(UTC).isoformat(),
                            "sha256": hashlib.sha256(data).hexdigest(),
                            "opens": prices,
                        },
                        f,
                    )
                break
            except (KeyError, ValueError, OSError, TypeError) as e:
                if attempt == 2:
                    print("Unmatched", url, str(e), flush=True)
                    return None
    item = json.loads(path.read_text(encoding="utf-8"))
    if item["url"] != url:
        raise ValueError(path)
    return item["opens"]


def main():
    arg = argparse.ArgumentParser()
    for key in ["prices", "gaps", "out"]:
        arg.add_argument(key, type=Path)
    args = arg.parse_args()
    if not args.out.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private outputs only")
    args.out.mkdir(parents=True, exist_ok=True)
    orig = pd.read_csv(args.prices / "old.csv")
    for i in orig.index:
        d = pd.read_csv(args.gaps / "control" / f"{i}.csv")
        orig.loc[i, ["enter_raw", "exit_raw"]] = d.open.iloc[[0, -1]].tolist()
    orig["adjusted"] = orig.exit_open / orig.entry_open
    sample = pd.read_csv(args.prices / "cohort.csv")
    rows = []
    for frame, group in [(orig, "exceptions"), (sample[sample.over], "sample")]:
        for x in frame.itertuples():
            code = x.ts_code[-2:].lower() + x.ts_code[:6]
            a, b = x.t_enter, x.t_exit
            raw = get(args.out, code, a, b, "")
            adj = get(args.out, code, a, b, "hfq")
            row = {
                "group": group,
                "reason": x.reason,
                "ym": x.ym,
                "ts_code": x.ts_code,
                "matched": bool(raw and adj),
            }
            if raw and adj:
                r = adj[b] / adj[a]
                row.update(
                    same_open=raw[a] == x.enter_raw and raw[b] == x.exit_raw,
                    vs_panel=abs(r - 1 - x.ret_open_1m) * 1e4,
                    vs_bao=abs(r - x.adjusted) * 1e4,
                )
            rows.append(row)
            print(len(rows), row, flush=True)
    details = pd.DataFrame(rows)
    details.to_csv(args.out / "matches.csv", index=False)
    summary = (
        details.assign(panel_ok=details.vs_panel.le(1), bao_ok=details.vs_bao.le(1))
        .groupby(["group", "reason"])
        .agg(
            n=("matched", "size"),
            matched=("matched", "sum"),
            raw_equal=("same_open", "sum"),
            panel_ok=("panel_ok", "sum"),
            bao_ok=("bao_ok", "sum"),
        )
    )
    summary.to_csv(args.out / "crosscheck.csv")
    print(summary.to_string())


if __name__ == "__main__":
    main()
