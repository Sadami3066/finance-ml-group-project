"""Select using only matured inner predictions, then evaluate frozen forecasts."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from Code.forward_eval import paired
from Code.forward_fit import DEV, KEY, SPEC, Y, choose, fold, rank_ic
from Code.portfolio import STRESS, rebalance, select
from tools.gaps.audit import replay
from tools.models.fit import BASE, GRIDS, panel, past_ic

MODELS = ["EP", "EQ3", "RIDGE3", "RF3", "GB", "LAMBDA", "MATCHED"]
COMPARISONS = [
    ("GB", "RF3"),
    ("GB", "RIDGE3"),
    ("LAMBDA", "GB"),
    ("MATCHED", "GB"),
    ("GB", "EP"),
    ("LAMBDA", "EP"),
    ("RF3", "EP"),
]


def dump(d, out, name):
    d.to_csv(out / (name + ".csv"), index=False, float_format="%.12g")


def select_folds(p, root, fit, out):
    b = root / "refit/base"
    grid = pd.read_parquet(b / "grid.parquet")
    history = p[p.ym >= "201801"].reset_index(drop=True)
    if not history[KEY].equals(grid[KEY]):
        raise ValueError("Historical keys")
    train = pd.read_csv(fit / "baseline_training.csv", index_col="year")
    for family in ["GB", "LAMBDA"]:
        g = pd.read_parquet(fit / (family + ".parquet")).reset_index(drop=True)
        if not history[KEY].equals(g[KEY]) or list(g.columns[2:]) != list(
            GRIDS[family]
        ):
            raise ValueError(family)
        grid = pd.concat([grid, g.drop(columns=KEY)], axis=1)
        train = train.join(
            pd.read_csv(fit / (family + "_training.csv"), index_col="year")
        )
    ic = rank_ic(grid.assign(**{Y: history[Y]}), list(grid.columns[2:]))
    if len(ic) != 60 or not np.isfinite(ic).all(axis=None):
        raise ValueError("Invalid monthly ranks")
    dump(ic.reset_index(), out, "candidates")
    pieces, rows = [], []
    for year in DEV["outer_years"]:
        tr, va, _ = fold(p, year)
        at = va.t_signal.min()
        past = past_ic(ic, p, at)
        chosen = {model: choose(past, params) for model, params in GRIDS.items()}
        chosen.update(
            EP="EP", EQ3="EQ3", MATCHED=chosen["GB"].replace("GB_", "LAMBDA_")
        )
        scores = grid.loc[grid.ym.str.startswith(str(year)), KEY].copy()
        scores["historical_mean"] = tr.groupby("ym")[Y].mean().mean()
        for model in MODELS:
            name = chosen[model]
            scores[model] = grid.loc[scores.index, name]
            # Training metrics for Ridge and RF come from the rechecked selected fit.
            trained = train.loc[year, model if model in MODELS[:4] else name]
            rows.append(
                {
                    "year": year,
                    "model": model,
                    "setting": name,
                    "asof": at.date(),
                    "training_months": tr.ym.nunique(),
                    "last_train_exit": tr.t_exit.max().date(),
                    "inner_months": len(past),
                    "last_inner": past.index[-1],
                    "last_inner_exit": p.loc[p.ym.isin(past.index), "t_exit"]
                    .max()
                    .date(),
                    "train_ic": trained,
                    "inner_ic": past[name].mean(),
                }
            )
        pieces.append(scores)
    scores = pd.concat(pieces, ignore_index=True)
    if not scores[KEY].equals(p.loc[p.ym >= "202001", KEY].reset_index(drop=True)):
        raise ValueError("Unpaired forecasts")
    scores.to_parquet(out.parent / "scores.parquet", index=False)
    return pd.DataFrame(rows)


def groups(g, model):
    # A common ordinal partition with the top ceil(N/5) names in Q5.
    ranked = g.sort_values([model, "ts_code"], ascending=[False, True]).copy()
    ranked["bucket"] = 5 - (np.arange(len(ranked)) * 5 // len(ranked))
    known = ranked.dropna(subset=[Y]).copy()
    known["hit"] = known[Y].rank(ascending=False, method="average") <= np.ceil(
        len(known) / 5
    )
    top = known[known.bucket.eq(5)]
    bucket = known.groupby("bucket")[Y].mean()
    if len(bucket) != 5 or not np.isfinite(bucket).all():
        raise ValueError("Insufficient quintile labels")
    return {
        **{f"q{k}": v for k, v in bucket.items()},
        "top_hits": int(top.hit.sum()),
        "top_known": len(top),
        "top_missing": int(ranked.bucket.eq(5).sum() - len(top)),
    }


def evaluate_predictions(v, folds, out):
    ic = rank_ic(v, MODELS)
    rows = []
    for model in MODELS:
        prev = None
        for ym, g in v.groupby("ym"):
            y = g.dropna(subset=[Y])
            rho = spearmanr(y[model], y[Y]).statistic
            if not np.isfinite(rho) or abs(rho - ic.loc[ym, model]) > 1e-12:
                raise ValueError("Independent Rank IC check")
            metrics = groups(g, model)
            s = g.set_index("ts_code")[model]
            row = dict(ym=ym, model=model, ic=rho, **metrics)
            if prev is not None:
                row["persistence"] = s.corr(prev, method="spearman")
            if model in ("RIDGE3", "RF3", "GB"):
                row["mse"] = ((y[Y] - y[model]) ** 2).mean()
                row["benchmark_mse"] = ((y[Y] - y.historical_mean) ** 2).mean()
            rows.append(row)
            prev = s
    monthly = pd.DataFrame(rows)
    monthly["hit_rate"] = monthly.top_hits / monthly.top_known
    dump(monthly, out, "monthly")
    summaries = []
    for (model, year), g in monthly.groupby(["model", monthly.ym.str[:4]]):
        z = g.ic
        summaries.append(
            {
                "model": model,
                "year": int(year),
                "outer_ic": z.mean(),
                "best": g.loc[z.idxmax(), "ym"],
                "best_ic": z.max(),
                "worst": g.loc[z.idxmin(), "ym"],
                "worst_ic": z.min(),
                "without_best": (z.sum() - z.max()) / 11,
            }
        )
    annual = folds.merge(pd.DataFrame(summaries), on=["model", "year"], validate="1:1")
    if len(annual) != 21 or annual.isna().any(axis=None):
        raise ValueError("Incomplete folds")
    dump(annual, out, "folds")
    return monthly


def portfolios(v, dest, out, *, models=MODELS, include_pool=False):
    """One target set per policy. Replay fees independently, then the D02 halts."""
    y = v.pivot(index="ym", columns="ts_code", values=Y)
    targets, flows = [], []
    for model in [*models, *(["POOL"] if include_pool else [])]:
        for policy in ["standard"] if model == "POOL" else ["standard", "buffer"]:
            old = set()
            months = []
            for ym, g in v.groupby("ym"):
                order = g.sort_values(
                    [model, "ts_code"], ascending=[False, True]
                ).ts_code.tolist()
                names = (
                    order if model == "POOL" else select(order, old, policy == "buffer")
                )
                kept = len(set(names) & old) / len(old) if old else np.nan
                old = set(names)
                targets.append(
                    pd.DataFrame(
                        {"ym": ym, "score": model, "policy": policy, "ts_code": names}
                    )
                )
                ids = y.columns.get_indexer(names)
                r = y.loc[ym].to_numpy()
                months.append((ym, ids, r[ids], np.nanmedian(r), kept))
            for bp in SPEC["costs"]["cost_bps_grid"]:
                for scenario, shock in STRESS.items():
                    cash, assets = 1.0, np.zeros(len(y.columns))
                    for ym, ids, returns, median, kept in months:
                        start = assets.sum() + cash
                        h, cash, buy, sell = rebalance(assets, cash, ids, bp / 10000)
                        if (h[ids] <= 0).any() or np.count_nonzero(h) != len(ids):
                            raise ValueError("Unexpected ideal target")
                        assets = np.zeros_like(h)
                        assets[ids] = h[ids] * (
                            1
                            + np.where(
                                np.isnan(returns),
                                median if shock is None else shock,
                                returns,
                            )
                        )
                        end = assets.sum() + cash
                        flows.append(
                            {
                                "ym": ym,
                                "score": model,
                                "policy": policy,
                                "bps": bp,
                                "assumption": scenario,
                                "nav": end,
                                "ret": end / start - 1,
                                "cash": cash,
                                "turnover": (buy + sell).sum() / start,
                                "retention": kept,
                                "missing": np.isnan(returns).sum(),
                            }
                        )
    book = pd.concat(targets, ignore_index=True)
    book.to_parquet(dest / "targets.parquet", index=False)
    f = pd.DataFrame(flows)
    main = f[(f.bps == 10) & (f.assumption == "median")]
    dump(main, out, "trades")
    keys = ["score", "policy", "bps", "assumption"]
    s = f.groupby(keys).agg(
        months=("ym", "size"),
        nav=("nav", "last"),
        turnover=("turnover", "mean"),
        mean_ret=("ret", "mean"),
        vol=("ret", "std"),
        missing=("missing", "sum"),
        retention=("retention", "mean"),
    )
    s["cagr"] = s.nav ** (12 / s.months) - 1
    s["vol"] *= np.sqrt(12)
    s["drawdown"] = f.groupby(keys).nav.apply(
        lambda a: (a / a.cummax().clip(lower=1) - 1).min()
    )
    dump(s.reset_index(), out, "costs")
    return book, f


def validate_and_halt(v, root, book, flows, dest, out):
    ref = root / "refit/eval/base"
    keys = ["score", "policy", "ym", "bps", "assumption"]

    def ordered(d):
        return (
            d[d.score.isin(MODELS[:4])]
            .set_index(keys)
            .sort_index()[["nav", "ret", "turnover", "cash"]]
        )

    original = pd.read_csv(ref / "ideal_monthly.csv", dtype={"ym": str})
    pd.testing.assert_frame_equal(
        ordered(flows), ordered(original), atol=1e-10, rtol=1e-10
    )
    nodes = pd.read_csv(root / "results/nodes.csv", parse_dates=["date"])
    dates = sorted(set(v.t_enter) | set(v.t_exit))
    if (
        dates != sorted(nodes.date.unique())
        or nodes.duplicated(["date", "ts_code"]).any()
    ):
        raise ValueError("Wrong suspension calendar")
    ledger = replay(v, nodes, book, dest, out / "trades.csv")

    def haltdata(d):
        return (
            d[(d["mode"] == "halt") & d.score.isin(MODELS[:4])]
            .set_index(keys[:3])
            .sort_index()[["nav", "ret", "turnover", "cash"]]
        )

    prior = pd.read_csv(root / "results/monthly.csv", dtype={"ym": str})
    pd.testing.assert_frame_equal(
        haltdata(prior), haltdata(ledger), atol=1e-10, rtol=1e-10
    )
    halt = ledger[ledger["mode"] == "halt"]
    dump(halt, out, "halts")
    return halt


def report(monthly, f, halt, out):
    main = f[(f.policy == "standard") & (f.assumption == "median")]

    def values(d, field):
        return d.pivot(index="ym", columns="score", values=field)

    net = values(main[main.bps == 10], "ret")
    gross = values(main[main.bps == 0], "ret")
    trade = values(main[main.bps == 10], "turnover")
    locked = values(halt[halt.policy == "standard"], "ret")
    metrics = {
        "ic": monthly.pivot(index="ym", columns="model", values="ic"),
        "hit": monthly.pivot(index="ym", columns="model", values="hit_rate"),
        "gross": gross,
        "turnover": trade,
        "net": net,
        "halt": locked,
    }
    rows = []
    for left, right in COMPARISONS:
        for name, m in metrics.items():
            diff = m[left] - m[right]
            years = diff.groupby(diff.index.str[:4]).mean()
            rows.append(
                dict(
                    left=left,
                    right=right,
                    metric=name,
                    best=diff.idxmax(),
                    worst=diff.idxmin(),
                    **paired(diff),
                    **years.to_dict(),
                )
            )
    dump(pd.DataFrame(rows), out, "pairs")
    rows = []
    for model, g in monthly.groupby("model"):
        values_ic = g.ic
        row = dict(
            model=model,
            ic=values_ic.mean(),
            icir=values_ic.mean() / values_ic.std(),
            positive=(values_ic > 0).sum(),
            hit=g.hit_rate.mean(),
            missing=g.top_missing.sum(),
            persistence=g.persistence.mean(),
            **g[[f"q{k}" for k in range(1, 6)]].mean().to_dict(),
        )
        if g.mse.notna().all():
            row.update(mse=g.mse.mean(), oos_r2=1 - g.mse.sum() / g.benchmark_mse.sum())
        for name, r in [("gross", gross), ("net", net), ("halt", locked)]:
            row[name + "_cagr"] = (1 + r[model]).prod() ** (1 / 3) - 1
        row["turnover"] = trade[model].mean()
        rows.append(row)
    summary = pd.DataFrame(rows)
    dump(summary, out, "summary")
    print(
        summary[
            [
                "model",
                "ic",
                "hit",
                "q1",
                "q5",
                "oos_r2",
                "gross_cagr",
                "net_cagr",
                "halt_cagr",
                "turnover",
            ]
        ].to_string(index=False)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fit", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--root", type=Path, default=BASE)
    args = parser.parse_args()
    dest = args.dest
    if not dest.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private output only")
    dest.mkdir(parents=True)
    out = dest / "public"
    out.mkdir()
    p = panel(args.root)
    folds = select_folds(p, args.root, args.fit, out)
    scores = pd.read_parquet(dest / "scores.parquet")
    v = scores.merge(p[KEY + [Y, "t_enter", "t_exit"]], on=KEY, validate="1:1")
    monthly = evaluate_predictions(v, folds, out)
    book, flows = portfolios(v, dest, out)
    halt = validate_and_halt(v, args.root, book, flows, dest, out)
    report(monthly, flows, halt, out)


if __name__ == "__main__":
    main()
