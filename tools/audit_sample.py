"""D05: reconcile public counts, optionally check private membership and weights."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "output/tables"
REPORT = ROOT / "output/sample.csv"
MONTHS = [100 * y + m for y in range(2020, 2023) for m in range(1, 13)]
MODELS = ["EP", "EQ3", "RIDGE3", "RF3"]
POOL = "POOL_EW_standard"
BOOKS = [f"{m}_{p}" for m in MODELS for p in ("standard", "buffer")] + [POOL]
KEY = ["ym", "ts_code"]
Y = "ret_open_1m"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def public_counts(months, trades):
    m = months.set_index("ym")
    require(m.index.tolist() == MONTHS, "Unexpected signal calendar")
    require(
        (m["count"].between(0, m["size"]) & (m["size"] > 0)).all(), "Invalid counts"
    )
    require(
        (trades.bps.eq(10) & trades.assumption.eq("median")).all(), "Wrong scenario"
    )
    counts = m[["size", "count"]].rename(columns={"size": "pool", "count": "observed"})
    counts["missing"] = counts.pool - counts.observed
    counts["target"] = (counts.pool + 4) // 5
    for field in ("count", "missing"):
        wide = trades.pivot(index="ym", columns="book", values=field)
        require(
            wide.index.tolist() == MONTHS and set(wide) == set(BOOKS), "Wrong books"
        )
        for book in BOOKS:
            expected = counts.pool if book == POOL else counts.target
            if field == "count":
                require(wide[book].eq(expected).all(), f"Wrong target count: {book}")
            elif book == POOL:
                require(wide[book].eq(counts.missing).all(), "Pool shortfall mismatch")
            else:
                require(
                    wide[book].between(0, np.minimum(expected, counts.missing)).all(),
                    f"Invalid missing count: {book}",
                )
                counts[book] = wide[book]
    return counts


def rebuild_targets(scores):
    """Construct targets using only scores and IDs, independently of Code.portfolio."""
    out = {}
    previous = {}
    for month, group in scores.groupby("ym"):
        n = len(group)
        k = (n + 4) // 5
        limit = (3 * n + 9) // 10
        out[month, POOL] = set(group.ts_code)
        for model in MODELS:
            order = group.sort_values(
                [model, "ts_code"], ascending=[False, True]
            ).ts_code.tolist()
            out[month, model + "_standard"] = set(order[:k])
            keep = [x for x in order[:limit] if x in previous.get(model, set())][:k]
            held = set(keep)
            fill = [x for x in order if x not in held]
            previous[model] = held.union(fill[: k - len(held)])
            out[month, model + "_buffer"] = previous[model]
    return out


def book_rows(frame):
    frame["ym"] = frame.ym.astype(int)
    frame["book"] = frame.score + "_" + frame.policy
    return frame


def private_check(counts, trades, fit, run):
    features = ["ep_neutral_z", "roe", "mom_open"]
    raw = pd.read_parquet(
        ROOT / "runs/baseline/development.parquet",
        filters=[("ym", ">=", "202001"), ("ym", "<=", "202212")],
        columns=KEY + features + [Y],
    )
    raw["ym"] = raw.ym.astype(int)
    raw = raw.set_index(KEY)
    require(raw.index.is_unique, "Duplicate stock-month")
    common = raw.loc[np.isfinite(raw[features]).all(axis=1)].sort_index()
    scores = pd.read_parquet(
        fit / "scores.parquet", columns=KEY + MODELS + ["RIDGE1", "RIDGE2"]
    )
    scores["ym"] = scores.ym.astype(int)
    require(
        scores.set_index(KEY).sort_index().index.equals(common.index),
        "Score keys differ from eligible universe",
    )
    require(np.isfinite(scores.drop(columns=KEY)).all().all(), "Nonfinite score")
    require(common.groupby(level="ym").size().equals(counts.pool), "Pool size mismatch")
    expected = rebuild_targets(scores)
    targets = book_rows(pd.read_parquet(run / "ideal_targets.parquet"))
    ledger = book_rows(pd.read_parquet(run / "ideal_trades_median_10bp.parquet"))
    require(
        np.isfinite(ledger.post).all() and ledger.post.ge(0).all(), "Invalid holding"
    )
    for frame in (targets, ledger[ledger.post > 0]):
        require(not frame.duplicated(KEY + ["book"]).any(), "Duplicate position")
        actual = frame.groupby(["ym", "book"]).ts_code.agg(set).to_dict()
        require(actual == expected, "Selected identities differ")

    # Only after matching the ex-ante stock lists do we inspect outcome availability.
    gaps = common[common[Y].isna()].index
    queue = pd.DataFrame(0.0, index=gaps, columns=BOOKS)
    t = trades.sort_values(["book", "ym"]).copy()
    t["pre"] = t.groupby("book").nav.shift(fill_value=1.0)
    flow = t.set_index(["ym", "book"])
    for key, rows in ledger[ledger.post > 0].groupby(["ym", "book"]):
        ref = flow.loc[key]
        pos = rows.set_index(KEY).post
        weights = pos[pos.index.isin(gaps)] / ref.pre
        require(
            len(weights) == ref.missing
            and abs(weights.sum() - ref.unknown_weight) <= 1e-10,
            f"Gap exposure mismatch: {key}",
        )
        queue.loc[weights.index, key[1]] = weights
    picked = queue.drop(columns=POOL).gt(0).any(axis=1)
    main = queue[["RF3_standard", "RF3_buffer", "RIDGE3_standard"]].gt(0).any(axis=1)
    queue["p3_gap"] = queue.RF3_standard - queue.RIDGE3_standard
    queue["p4_gap"] = queue.RF3_buffer - queue.RF3_standard
    queue["primary"] = main
    queue["selected"] = picked
    queue["priority"] = queue[["p3_gap", "p4_gap"]].abs().max(axis=1)
    print(
        "Distinct missing stock-months:",
        len(queue),
        "any selection:",
        picked.sum(),
        "P3/P4:",
        main.sum(),
    )
    for label, left, right in (
        ("P3", "RF3_standard", "RIDGE3_standard"),
        ("P4", "RF3_buffer", "RF3_standard"),
    ):
        a, b = queue[left].gt(0), queue[right].gt(0)
        print(
            label,
            "left only, both, right only:",
            (a & ~b).sum(),
            (a & b).sum(),
            (~a & b).sum(),
        )
    print("Unique tickers with gaps:", gaps.get_level_values("ts_code").nunique())
    print(
        "Maximum missing weight by book:",
        t.groupby("book").unknown_weight.max().to_dict(),
    )
    return queue.sort_values(
        ["primary", "priority", "selected"], ascending=False, kind="stable"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--write", action="store_true", help="Refresh the public counts only"
    )
    parser.add_argument(
        "--local",
        metavar="ID",
        help="Write a private follow-up list under .private/audit",
    )
    parser.add_argument("--fit", default="dev2fit01")
    parser.add_argument("--run", default="dev2main01")
    args = parser.parse_args()
    trades = book_rows(pd.read_csv(TABLES / "trades_base.csv"))
    counts = public_counts(pd.read_csv(TABLES / "monthly_ic.csv"), trades)
    if args.local:
        require(
            all(x.isascii() and x.isalnum() for x in [args.local, args.fit, args.run]),
            "Use alphanumeric IDs",
        )
        dest = ROOT / ".private/audit" / args.local
        queue = private_check(
            counts,
            trades,
            ROOT / "runs" / args.fit / "base",
            ROOT / "runs" / args.run / "base",
        )
        dest.mkdir(parents=True, exist_ok=False)
        queue.to_csv(dest / "missing.csv")
    text = counts.to_csv(lineterminator="\n")
    if args.write:
        REPORT.write_text(text, encoding="utf-8")
    require(REPORT.read_text(encoding="utf-8") == text, "Refresh output/sample.csv with --write")
    print("Total counts:", counts.sum().to_dict())
    print(
        "Months with gaps:",
        counts.missing.gt(0).sum(),
        "Largest month:",
        counts.missing.idxmax(),
        counts.missing.max(),
    )


if __name__ == "__main__":
    main()
