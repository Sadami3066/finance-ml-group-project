"""Evaluate frozen leave-one-out predictions and seven-feature portfolio paths."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from Code.forward_eval import paired, replay
from Code.forward_fit import KEY, Y, rank_ic
from tools.gaps.audit import replay as replay_halts
from tools.models.evaluate import dump, portfolios
from tools.models.fit import BASE, panel
from tools.study.cross import ABLATIONS, MODELS


def contrast(d):
    years = d.groupby(d.index.str[:4]).mean().to_dict()
    return {**paired(d), "before2022": d.loc[:"202112"].mean(), **years}


def check_path(actual, expected, cols):
    pd.testing.assert_frame_equal(actual[cols], expected[cols], atol=1e-10, rtol=0)


def removals(v, out):
    old = pd.read_csv("output/report/cross/monthly.csv", dtype={"ym": str})
    paths, rows = [], []
    for m in MODELS:
        ic = rank_ic(v, [m + "_" + k for k in ABLATIONS])
        if not np.isfinite(ic).all(axis=None):
            raise ValueError("Invalid IC")
        for ym, g in v.dropna(subset=[Y]).groupby("ym"):
            for col in ic.columns:
                np.testing.assert_allclose(
                    spearmanr(g[col], g[Y]).statistic,
                    ic.at[ym, col],
                    atol=1e-12,
                    rtol=0,
                )
        full = None
        for k in ABLATIONS:
            col = m + "_" + k
            path = replay(v, col)
            path["ic"] = ic[col]
            paths.append(path.assign(model=m, omitted=k).reset_index())
            if k == "SP":
                full = path
                prior = old[(old.model == m) & (old.inputs == "SP")].set_index("ym")
                check_path(full, prior, ["ic", "ret", "turnover", "nav"])
                continue
            for metric in ("ic", "ret"):
                rows.append(
                    {
                        "model": m,
                        "omitted": k,
                        "metric": metric,
                        **contrast(full[metric] - path[metric]),
                    }
                )
    dump(pd.concat(paths), out, "monthly")
    dump(pd.DataFrame(rows), out, "effects")


def policies(v, dest, out):
    scores = ["EP"] + [m + "_SP" for m in MODELS]
    v["EP"] = v.z_ep
    book, flows = portfolios(v, dest, out, models=scores)
    nodes = pd.read_csv(BASE / "results/nodes.csv", parse_dates=["date"])
    if sorted(nodes.date.unique()) != sorted(set(v.t_enter) | set(v.t_exit)):
        raise ValueError("Invalid halt calendar")
    ledger = replay_halts(v, nodes, book, dest, out / "trades.csv")
    halt = ledger[ledger["mode"] == "halt"]
    dump(halt, out, "halts")
    ideal = flows[flows.assumption == "median"]
    standard = ideal[ideal.bps == 10]
    for frame, name in [(standard, "trades"), (halt, "halts")]:
        old = pd.read_csv(f"output/report/models/{name}.csv", dtype={"ym": str})

        def ep(t):
            return t[t.score == "EP"].set_index(["policy", "ym"]).sort_index()

        check_path(ep(frame), ep(old), ["nav", "ret", "turnover"])
    rows = []

    def series(frame):
        return frame.pivot(index="ym", columns=["score", "policy"], values="ret")

    gross = series(ideal[ideal.bps == 0])
    for mode, frame in [("ideal", standard), ("halt", halt)]:
        ret = series(frame)
        for score in scores:
            pairs = [("buffer-standard", (score, "buffer"), (score, "standard"))]
            if score != "EP":
                pairs.extend(
                    (policy + "-EP", (score, policy), ("EP", policy))
                    for policy in ("standard", "buffer")
                )
            for label, a, b in pairs:
                rows.append(
                    {
                        "mode": mode,
                        "score": score,
                        "comparison": label,
                        **contrast(ret[a] - ret[b]),
                    }
                )
    dump(pd.DataFrame(rows), out, "comparisons")
    net = series(standard)
    market = v.groupby("ym")[Y].mean().reindex(net.index)
    if not np.isfinite(market).all():
        raise ValueError("Missing equal-weight market return")
    dump(market.rename("pool_mean").reset_index(), out, "market")
    states = []
    for label, mask in [("positive", market > 0), ("nonpositive", market <= 0)]:
        for score, policy in net.columns:
            r = net.loc[mask, (score, policy)]
            delta = r - net.loc[mask, ("EP", policy)]
            states.append(
                {
                    "state": label,
                    "score": score,
                    "policy": policy,
                    "months": len(r),
                    "mean_net": r.mean(),
                    "vs_ep": delta.mean(),
                    "wins": (delta > 0).sum(),
                    "worst_delta": delta.min(),
                    "best_delta": delta.max(),
                }
            )
    dump(pd.DataFrame(states), out, "states")
    decomposition = []
    for s in scores:
        gross_delta = gross[s, "buffer"] - gross[s, "standard"]
        net_delta = net[s, "buffer"] - net[s, "standard"]
        decomposition.append(
            pd.DataFrame(
                {
                    "score": s,
                    "gross_delta": gross_delta,
                    "saved_drag": net_delta - gross_delta,
                    "net_delta": net_delta,
                }
            ).reset_index()
        )
    dump(pd.concat(decomposition), out, "buffer")


def evaluate(root, dest):
    if not all(
        p.resolve().is_relative_to(Path(".private").resolve()) for p in [root, dest]
    ):
        raise ValueError("Private directories required")
    p = panel(BASE)
    v = p[p.ym >= "202001"].reset_index(drop=True)
    pred = pd.concat(
        [pd.read_parquet(root / f"{y}.parquet") for y in range(2020, 2023)],
        ignore_index=True,
    )
    pd.testing.assert_frame_equal(v[KEY], pred[KEY])
    cols = [m + "_" + k for m in MODELS for k in ABLATIONS]
    if not np.isfinite(pred[cols]).all(axis=None) or v[Y].count() != 82103:
        raise ValueError("Invalid prediction or coverage")
    v[cols] = pred[cols]
    out = dest / "public"
    dest.mkdir(parents=True)
    out.mkdir()
    removals(v, out)
    policies(v, dest, out)


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]), Path(sys.argv[2]))
