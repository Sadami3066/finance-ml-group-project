"""D02. Audit exact endpoints and replay fixed targets. No label edits or training."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_eval import paired
from Code.forward_fit import KEY, Y, source

FEE = 0.001
DATES = ["t_enter", "t_exit"]


def inspect_quotes(d):
    if not d.index.is_unique or not d.index.is_monotonic_increasing:
        raise ValueError("Invalid daily keys")
    traded = (d.tradestatus == 1) & (d.volume > 0) & (d.open > 0) & (d.close > 0)
    paused = (d.tradestatus == 0) & (d.volume.eq(0) | d.volume.isna())
    d = d.copy()
    d["state"] = np.select([traded, paused], ["open", "halt"], default="unknown")
    actual = d.index.to_series().where(traded)
    d["prior"] = actual.ffill().shift()
    d["next_trade"] = actual.bfill().shift(-1)
    prior_close = d.close.where(traded).ffill().shift()
    d["mark"] = d.open.where(traded, prior_close.where(paused))
    return d


def audit(v, queue, quotes, dest):
    q = pd.read_csv(queue, dtype={"ym": str})
    missing = v.loc[v[Y].isna(), KEY]
    if (len(v), len(q), q.ts_code.nunique(), q.primary.sum()) != (
        82228,
        125,
        96,
        28,
    ) or not missing.sort_values(KEY).reset_index(drop=True).equals(
        q[KEY].sort_values(KEY).reset_index(drop=True)
    ):
        raise ValueError("Mismatch with D05 queue")
    m = json.loads((quotes / "manifest.json").read_text(encoding="utf-8"))
    if set(m["queries"]) != set(q.ts_code) | {"300114.SZ"} or m["adjustflag"] != "1":
        raise ValueError("Check quote manifest")
    cal = v[["ym"] + DATES].drop_duplicates().sort_values("ym")
    if (
        len(cal) != 36
        or not np.array_equal(cal.t_enter.values[1:], cal.t_exit.values[:-1])
        or cal.t_exit.iloc[-1] != pd.Timestamp("20230201")
    ):
        raise ValueError("Monthly calendar")
    endpoints = pd.DatetimeIndex([*cal.t_enter, cal.t_exit.iloc[-1]])
    frames = {}
    for code, info in m["queries"].items():
        path = quotes / (code + ".csv")
        if hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError(code)
        d = pd.read_csv(path, parse_dates=["date"], index_col="date")
        if (
            len(d) != info["rows"]
            or not d.code.eq(code[-2:].lower() + "." + code[:6]).all()
            or (code != "302132.SZ" and not d.adjustflag.eq(1).all())
            or d.index.max() > endpoints[-1]
        ):
            raise ValueError(code)
        frames[code] = inspect_quotes(d)
    # The modern alias returned unadjusted prices. Use the historical listing only.
    legacy = frames.pop("300114.SZ")
    pd.testing.assert_frame_equal(
        legacy[["volume", "tradestatus"]],
        frames["302132.SZ"][["volume", "tradestatus"]],
    )
    frames["302132.SZ"] = legacy
    frames = {k: frame.reindex(endpoints) for k, frame in frames.items()}
    nodes = pd.concat(frames, names=["ts_code", "date"]).reset_index()
    nodes["state"] = nodes.state.fillna("absent")
    pairs = v.loc[v.ts_code.isin(frames), KEY + DATES + [Y]].copy()
    for day, side in zip(DATES, ["entry", "exit"]):
        right = nodes.set_index(["ts_code", "date"]).add_prefix(side + "_")
        pairs = pairs.join(right, on=["ts_code", day], validate="m:1")
    normal = pairs.entry_state.eq("open") & pairs.exit_state.eq("open")
    pairs["error_bp"] = (
        (pairs.exit_open / pairs.entry_open - 1).where(normal) - pairs[Y]
    ).abs() * 10000
    known = pairs[pairs[Y].notna()]
    known.to_csv(dest / "controls.csv", index=False)
    print(
        "Controls",
        len(known),
        "unpaired",
        known.error_bp.isna().sum(),
        "within 1 bp",
        known.error_bp.le(1).sum(),
        "max",
        known.error_bp.max(),
    )
    print(
        known.loc[
            ~known.error_bp.le(1), KEY + ["error_bp", "entry_state", "exit_state"]
        ].head()
    )
    cases = q.merge(pairs, on=KEY, validate="1:1")
    cases.to_csv(dest / "cases.csv", index=False)
    print(
        cases.groupby(["entry_state", "exit_state"]).agg(
            n=("ym", "size"), primary=("primary", "sum"), selected=("selected", "sum")
        )
    )
    # Count exact gap endpoints separately from other monthly boundaries.
    # Old holdings can remain frozen even after they leave the signal pool.
    affected = pd.concat(
        [
            cases.loc[cases[side + "_state"].eq("halt"), ["ts_code", day]].rename(
                columns={day: "date"}
            )
            for side, day in zip(["entry", "exit"], DATES)
        ]
    )
    affected = affected.value_counts().rename("uses").reset_index()
    nodes = nodes.merge(affected, how="left", on=["ts_code", "date"], validate="1:1")
    halts = nodes[nodes.uses.notna()]
    print(
        "Distinct halt endpoints by number of gaps", halts.uses.value_counts().to_dict()
    )
    print("Zero vs blank volume", halts.volume.eq(0).sum(), halts.volume.isna().sum())
    cases.groupby(["entry_state", "exit_state"]).agg(
        total=("ym", "size"), selected=("selected", "sum"), primary=("primary", "sum")
    ).to_csv(dest / "counts.csv")
    nodes.to_csv(dest / "nodes.csv", index=False)
    print(
        "Halted boundaries",
        len(halts),
        "no resumption",
        halts.next_trade.isna().sum(),
        "terminal",
        len(halts[halts.date == endpoints[-1]]),
    )
    print(halts[halts.next_trade.isna()][["date", "ts_code"]].head())
    if (
        not pairs[["entry_state", "exit_state"]].isin(["open", "halt"]).all(axis=None)
        or known.error_bp.isna().any()
        or normal[pairs[Y].isna()].any()
    ):
        raise ValueError("Review unresolved endpoints before replay")
    if (
        halts.prior.isna().any()
        or halts[halts.date < endpoints[-1]].next_trade.isna().any()
    ):
        raise ValueError("Review missing prices or unresolved settlement")
    return nodes, cases


def trade(assets, cash, ids, blocked):
    if len(ids) == 0 or len(np.unique(ids)) != len(ids):
        raise ValueError("Empty or repeated targets")
    pre = assets.sum() + cash
    want = np.zeros_like(assets)
    want[ids] = pre / len(ids)
    locked = want - assets
    want[blocked] = assets[blocked]
    sell = np.maximum(assets - want, 0)
    cash += sell.sum() * (1 - FEE)
    buy = np.maximum(want - assets, 0)
    need = buy.sum() * (1 + FEE)
    if need:
        buy *= min(1, cash / need)
    cash -= buy.sum() * (1 + FEE)
    post = assets - sell + buy
    if (
        cash < -1e-10
        or not np.isclose(
            post.sum() + cash, pre - (sell + buy).sum() * FEE, rtol=1e-11, atol=1e-12
        )
        or (buy[blocked] + sell[blocked]).any()
    ):
        raise ValueError("Invalid trade or cash balance")
    return post, max(0, cash), buy, sell, np.where(blocked, locked, 0)


def replay(v, nodes, targets, dest, reference="output/tables/trades_base.csv"):
    y = v.pivot(index="ym", columns="ts_code", values=Y)
    state = nodes.pivot(index="date", columns="ts_code", values="state").reindex(
        columns=y.columns
    )
    blocked = state.eq("halt").to_numpy()
    marks = (
        nodes.pivot(index="date", columns="ts_code", values="mark")
        .reindex(columns=y.columns)
        .to_numpy()
    )
    change = marks[1:] / marks[:-1] - 1
    if (
        targets.duplicated(["score", "policy"] + KEY).any()
        or not targets.set_index(KEY).index.isin(v.set_index(KEY).index).all()
    ):
        raise ValueError("Invalid targets")
    results, traces = [], []
    for (score, policy), book in targets.groupby(["score", "policy"]):
        for mode in ["median", "halt"]:
            cash, assets = 1.0, np.zeros(len(y.columns))
            for i, (ym, r) in enumerate(y.iterrows()):
                ids = y.columns.get_indexer(book.loc[book.ym == ym, "ts_code"])
                pre = assets.sum() + cash
                stop = blocked[i] & (mode == "halt")
                hold, cash, buy, sell, locked = trade(assets, cash, ids, stop)
                active = hold > 0
                use_mark = active & (blocked[i] | blocked[i + 1]) & (mode == "halt")
                ret = (
                    r.fillna(r.median()).to_numpy()
                    if mode == "median"
                    else np.where(use_mark, change[i], r)
                )
                if not np.isfinite(ret[active]).all() or (ret[active] <= -1).any():
                    raise ValueError(("Unpriced holding", ym))
                assets = np.where(active, hold * (1 + ret), 0.0)
                end = cash + assets.sum()
                results.append(
                    {
                        "ym": ym,
                        "score": score,
                        "policy": policy,
                        "mode": mode,
                        "nav": end,
                        "ret": end / pre - 1,
                        "turnover": (buy + sell).sum() / pre,
                        "cash": cash,
                        "blocked_buy": (locked > 0).sum(),
                        "blocked_sell": (locked < 0).sum(),
                        "marked": use_mark.sum(),
                        "frozen_end": assets[blocked[i + 1]].sum() / end,
                    }
                )
                if mode == "halt":
                    idx = active | (sell > 0) | (locked != 0)
                    traces.append(
                        pd.DataFrame(
                            {
                                "ym": ym,
                                "score": score,
                                "policy": policy,
                                "ts_code": y.columns[idx],
                                "post": hold[idx],
                                "buy": buy[idx],
                                "sell": sell[idx],
                                "blocked_delta": locked[idx],
                                "estimated": use_mark[idx],
                                "end": assets[idx],
                            }
                        )
                    )
    ledger = pd.DataFrame(results)
    base = pd.read_csv(reference, dtype={"ym": str})
    keys = ["score", "policy", "ym"]
    metrics = ["ret", "nav", "turnover", "cash"]

    def ordered(frame):
        return frame.set_index(keys).sort_index()[metrics]

    pd.testing.assert_frame_equal(
        ordered(ledger[ledger["mode"] == "median"]),
        ordered(base),
        atol=1e-10,
        rtol=1e-10,
    )
    pd.concat(traces).to_parquet(dest / "ledger.parquet", index=False)
    ledger.to_csv(dest / "monthly.csv", index=False)
    return ledger


def summarize(ledger, cases, dest):
    rows = []
    for (score, policy, mode), g in ledger.groupby(["score", "policy", "mode"]):
        w = cases.groupby("ym")[score + "_" + policy].sum()
        rows.append(
            {
                "score": score,
                "policy": policy,
                "mode": mode,
                "cagr": g.nav.iloc[-1] ** (1 / 3) - 1,
                "mean_turnover": g.turnover.mean(),
                "original_gap_weight_max": w.max(),
                "blocked_buy": g.blocked_buy.sum(),
                "blocked_sell": g.blocked_sell.sum(),
                "marked": g.marked.sum(),
                "terminal_frozen": g.frozen_end.iloc[-1] if mode == "halt" else 0,
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(dest / "impact.csv", index=False, float_format="%.12g")
    print(out[out["mode"] == "halt"].to_string(index=False))
    deltas = []
    for mode, group in ledger.groupby("mode"):
        r = group.pivot(index="ym", columns=["score", "policy"], values="ret")
        rf = r["RF3", "standard"]
        for key, diff in [
            ("P3", rf - r["RIDGE3", "standard"]),
            ("P4", r["RF3", "buffer"] - rf),
        ]:
            deltas.append(dict(comparison=key, mode=mode, **paired(diff)))
    stats = pd.DataFrame(deltas)
    print(stats.to_string(index=False))
    stats.to_csv(dest / "paired.csv", index=False, float_format="%.12g")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("queue", type=Path)
    parser.add_argument("quotes", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument(
        "--targets",
        type=Path,
        default=Path("runs/dev2main01/base/ideal_targets.parquet"),
    )
    args = parser.parse_args()
    if not args.dest.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private outputs only")
    args.dest.mkdir(parents=True)
    p = source()
    v = p[p.ym >= "202001"]
    nodes, cases = audit(v, args.queue, args.quotes, args.dest)
    ledger = replay(v, nodes, pd.read_parquet(args.targets), args.dest)
    summarize(ledger, cases, args.dest)


if __name__ == "__main__":
    main()
