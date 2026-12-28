"""Ranking statistics from the published monthly IC paths (post-hoc, descriptive).

Reads output/report/forward/{holdout,development}/core_monthly.csv and writes
ranking_stats.csv with per-score mean Rank IC, sample standard deviation
(ddof=1), ICIR, positive-month share and yearly means. Uses only public,
already published outputs; no stock-level data, no new hypotheses.
"""

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCORES = ["EP", "EQ3", "R1", "R3", "RF3", "R7", "RF7", "GB7", "LM7"]


def stats(path):
    d = pd.read_csv(path, dtype={"ym": str})
    m = d[
        (d["mode"] == "standard") & (d["bps"] == 10) & (d["assumption"] == "median")
    ]
    rows = []
    for score in SCORES:
        s = m[m["score"] == score].set_index("ym")["ic"].dropna()
        row = {"score": score, "months": int(len(s))}
        if not len(s):
            rows.append(row)
            continue
        mean = float(s.mean())
        std = float(s.std(ddof=1))
        row.update(
            mean_ic=round(mean, 6),
            ic_std=round(std, 6),
            icir=round(mean / std, 6) if std else None,
            positive_months=int((s > 0).sum()),
        )
        for year in sorted({i[:4] for i in s.index}):
            row[f"ic_{year}"] = round(float(s[s.index.str.startswith(year)].mean()), 6)
        rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("period", choices=["holdout", "development"])
    args = parser.parse_args()
    src = ROOT / "output/report/forward" / args.period / "core_monthly.csv"
    out = ROOT / "output/report/forward" / args.period / "ranking_stats.csv"
    if not src.is_file():
        raise SystemExit(f"Missing {src}")
    result = stats(src)
    result.to_csv(out, index=False, float_format="%.6g", lineterminator="\n")
    print(f"wrote {out.relative_to(ROOT)}")
    print(result.to_string(index=False))
