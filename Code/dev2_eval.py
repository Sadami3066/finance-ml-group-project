"""Evaluate development predictions and two predeclared annual decision rules."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .dev2_fit import DEV, KEY, SPEC, TOL, Y, panel, source
from .models import SCORES, rank_ic
from .portfolio import rebalance, select, simulate

COST = SPEC["costs"]["primary_cost_bps"]


def prior_state(p):
    groups = p.groupby("ym")
    market = groups[Y].mean()
    ends = groups.t_exit.max()
    result = []
    for ym, at in groups.t_signal.min().items():
        if ym < "202001":
            continue
        history = market[ends < at].tail(DEV["state_months"])
        if len(history) != DEV["state_months"] or history.isna().any():
            raise ValueError("Missing market state")
        result.append(
            {
                "ym": ym,
                "prior_end": history.index[-1],
                "prior_ret": (1 + history).prod() - 1,
            }
        )
    return pd.DataFrame(result).set_index("ym")


def replay(frame, score):
    """Ordinary holdings. The candidate is fixed for each inner replay."""
    ids = pd.Index(sorted(frame.ts_code.unique()))
    assets, cash = np.zeros(len(ids)), 1.0
    series = []
    for ym, g in frame.groupby("ym"):
        ranked = g.sort_values([score, "ts_code"], ascending=[False, True])
        kept = select(
            ranked.ts_code.tolist(),
            set(),
            False,
            SPEC["portfolio"]["selection_fraction"],
        )
        idx = ids.get_indexer(kept)
        pre = assets.sum() + cash
        pos, cash, buy, sell = rebalance(assets, cash, idx, COST / 10000)
        r = ranked.set_index("ts_code").loc[kept, Y].fillna(g[Y].median()).to_numpy()
        assets = pos
        assets[idx] *= 1 + r
        end = assets.sum() + cash
        series.append(
            {
                "ym": ym,
                "ret": end / pre - 1,
                "turnover": (buy.sum() + sell.sum()) / pre,
                "nav": end,
            }
        )
    return pd.DataFrame(series).set_index("ym")


def decide(grid, folds):
    decisions = []
    for row in folds[folds.year.isin(DEV["outer_years"])].itertuples():
        hist = grid[grid.t_exit < pd.Timestamp(row.fit)]
        if hist.ym.nunique() != row.inner or hist.ym.max() != str(int(row.inner_last)):
            raise ValueError("Misaligned selector")
        ep = replay(hist, "EP").ret.mean()
        rf = replay(hist, row.forest).ret.mean()
        decisions.append(
            {
                "year": row.year,
                "forest": row.forest,
                "through": hist.ym.max(),
                "ep_ic": row.inner_ep,
                "rf_ic": row.inner_rf,
                "ep_net": ep,
                "rf_net": rf,
                "by_ic": "RF3" if row.inner_rf > row.inner_ep + TOL else "EP",
                "by_net": "RF3" if rf > ep else "EP",
            }
        )
    return pd.DataFrame(decisions).set_index("year")


def paired(s):
    x = s.to_numpy()
    if len(x) != 36 or not np.isfinite(x).all():
        raise ValueError("Incomplete outer comparison")
    rng = np.random.default_rng(DEV["seed"])
    k = DEV["block_length"]
    starts = rng.integers(0, len(x) - k + 1, (DEV["draws"], int(np.ceil(len(x) / k))))
    ix = (starts[:, :, None] + np.arange(k)).reshape(len(starts), -1)[:, : len(x)]
    lo, hi = np.quantile(x[ix].mean(axis=1), [0.025, 0.975])
    return {
        "mean": x.mean(),
        "wins": (x > 0).sum(),
        "tied": (x == 0).sum(),
        "without_best": (x.sum() - x.max()) / (len(x) - 1),
        "low": lo,
        "high": hi,
    }


def export(df, out, name):
    df.to_csv(out / (name + ".csv"), index=False, float_format="%.12g")


def evaluate(inp, out):
    p = source()
    state = prior_state(p)
    shared = out / "aggregate"
    shared.mkdir(parents=True)
    monthlies = {}
    portfolios = []
    parameters = {}
    contrasts = []
    paths = []
    for scenario in DEV["scenarios"]:
        print("Evaluate", scenario, flush=True)
        src = inp / scenario
        data = panel(p, scenario)[KEY + ["t_exit", Y]]
        scores = pd.read_parquet(src / "scores.parquet")
        grid = pd.read_parquet(src / "grid.parquet")
        folds = pd.read_csv(src / "folds.csv")
        parameters[scenario] = folds.assign(scenario=scenario)
        outer = data[data.ym >= "202001"]
        if not outer[KEY].reset_index(drop=True).equals(scores[KEY]):
            raise ValueError("Different eligible pool")
        v = scores.merge(outer, on=KEY, validate="1:1")
        anchor = {"short": "base", "stale": "matched"}.get(scenario, scenario)
        fixed = parameters[anchor].set_index("year").forest
        ref = pd.concat(
            [
                grid.loc[grid.ym.str.startswith(str(y)), KEY + [fixed[y]]].rename(
                    columns={fixed[y]: "fixed_rf"}
                )
                for y in DEV["outer_years"]
            ]
        )
        v = v.merge(ref, on=KEY, validate="1:1", how="left")
        cols = [*SCORES, "RF1", "fixed_rf"]
        if scenario == "base":
            decisions = decide(grid.merge(data, on=KEY, validate="1:1"), folds)
            export(decisions.reset_index(), shared, "decisions")
            for col in ["by_ic", "by_net"]:
                which = v.ym.str[:4].astype(int).map(decisions[col])
                v[col] = np.where(which == "RF3", v.RF3, v.EP)
                cols.append(col)
        if not np.isfinite(v[cols]).all().all():
            raise ValueError("Non-finite scores")
        ic = rank_ic(v, cols)
        monthly = ic.join(v.groupby("ym")[Y].agg(["size", "count"])).join(state)
        monthly["scenario"] = scenario
        monthlies[scenario] = monthly
        sub = out / scenario
        sub.mkdir()
        summary = simulate(v, SPEC, sub)
        portfolios.append(summary.assign(scenario=scenario))
        flows = pd.read_csv(sub / "ideal_monthly.csv", dtype={"ym": str})
        main = flows[(flows.bps == COST) & (flows.assumption == "median")]
        net = main.pivot(index="ym", columns=["score", "policy"], values="ret")
        if scenario == "base":
            for key in ["EP", "RF3", "by_ic", "by_net"]:
                r = replay(v, key)
                if key in ("EP", "RF3"):
                    np.testing.assert_allclose(
                        r.ret, net[key, "standard"], rtol=0, atol=1e-12
                    )
                paths.append(r.assign(rule=key, ic=ic[key]).reset_index())
            n = main.loc[
                (main.score == "EP") & (main.policy == "standard"), ["ym", "count"]
            ].copy()
            for b in DEV["budgets_yuan"]:
                n["yuan_" + str(b)] = b / n["count"]
            export(n, shared, "budget")
        for name, diff in {
            "RF3-EP": ic.RF3 - ic.EP,
            "RF1-EP": ic.RF1 - ic.EP,
            "RF3-RF1": ic.RF3 - ic.RF1,
            "P1": ic.RIDGE3 - ic.RIDGE1,
            "P2": ic.RF3 - ic.RIDGE3,
            "P3": net["RF3", "standard"] - net["RIDGE3", "standard"],
            "P4": net["RF3", "buffer"] - net["RF3", "standard"],
            "RF3-EP_net": net["RF3", "standard"] - net["EP", "standard"],
        }.items():
            contrasts.append(dict(scenario=scenario, pair=name, **paired(diff)))
        export(main, shared, "trades_" + scenario)
    for change, control in [
        ("short", "base"),
        ("matched", "base"),
        ("stale", "matched"),
    ]:
        for col in ["EP", "RF3", "fixed_rf", "RIDGE3"]:
            diff = monthlies[change][col] - monthlies[control][col]
            contrasts.append(
                dict(scenario=change + "-" + control, pair=col, **paired(diff))
            )
    all_ic = pd.concat(monthlies.values()).reset_index()
    parts = []
    for scenario, g in all_ic.groupby("scenario"):
        groups = [
            ("all", g),
            *g.groupby(g.ym.str[:4]),
            *g.groupby(np.where(g.prior_ret > 0, "positive", "nonpositive")),
        ]
        for name, part in groups:
            d = part.RF3 - part.EP
            parts.append(
                dict(
                    scenario=scenario,
                    period=name,
                    months=len(part),
                    rows=part["size"].sum(),
                    valid=part["count"].sum(),
                    **part[[*SCORES, "RF1", "fixed_rf"]].mean().to_dict(),
                    gap=d.mean(),
                    wins=(d > 0).sum(),
                    mean_win=d[d > 0].mean(),
                    mean_loss=d[d < 0].mean(),
                )
            )
    export(pd.DataFrame(parts), shared, "conditions")
    export(pd.concat(parameters.values()), shared, "folds")
    export(pd.concat(portfolios), shared, "portfolios")
    export(pd.concat(paths), shared, "choices")
    export(pd.DataFrame(contrasts), shared, "paired")
    export(all_ic, shared, "monthly_ic")
    export(
        pd.concat(
            [
                pd.read_csv(inp / s / "inner.csv").assign(scenario=s)
                for s in DEV["scenarios"]
            ]
        ),
        shared,
        "candidate_ic",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fit")
    parser.add_argument("run")
    args = parser.parse_args()
    if any(not name.isalnum() for name in (args.fit, args.run)):
        raise ValueError("Use run names")
    evaluate(Path("runs") / args.fit, Path("runs") / args.run)
