"""Development-only paired replays, exposure checks and penalized holdings."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_eval import paired
from Code.forward_fit import KEY, Y, rank_ic
from Code.portfolio import rebalance
from tools.models.evaluate import MODELS, dump, portfolios
from tools.models.fit import BASE, panel

B = BASE / "refit/base"


def z(x):
    return (x - x.mean()) / x.std(ddof=0)


def neutral(g):
    a = g[MODELS + ["ln_mv"]]
    d = a - a.groupby(g.l1_code).transform("mean")
    x = d.pop("ln_mv").to_numpy()
    r = z(d - np.outer(x, x @ d / (x @ x)))
    np.testing.assert_allclose(r.groupby(g.l1_code).mean(), 0, atol=1e-8)
    np.testing.assert_allclose(x @ r / len(x), 0, atol=1e-8)
    return r


def weights(mu, old, sector, penalty):
    n = len(mu)
    targets = np.bincount(sector) / n
    lo = np.full(len(targets), -10.0)
    hi = -lo
    for _ in range(60):
        mid = (lo + hi) / 2
        u = (mu - mid[sector]) / 5 - old
        w = np.clip(old + np.sign(u) * np.maximum(abs(u) - penalty / 5, 0), 0, 0.003)
        over = np.bincount(sector, weights=w) > targets
        lo = np.where(over, mid, lo)
        hi = np.where(over, hi, mid)
    np.testing.assert_allclose(
        np.bincount(sector, weights=w), targets, atol=1e-10, rtol=0
    )
    return w


def optimize(p, v, dest):
    history = pd.read_parquet(B / "grid.parquet").merge(
        p[KEY + [Y, "t_exit"]], on=KEY, validate="1:1"
    )
    rows = []
    books = []
    for cost in [0, 0.001]:
        prior = pd.Series(dtype=float)
        for f in pd.read_csv(B / "folds.csv").dropna(subset=["forest"]).itertuples():
            h = history[history.t_exit < pd.Timestamp(f.fit)].copy()
            h["s"] = h.groupby("ym")[f.forest].transform(z)
            h = h.dropna(subset=[Y])
            slopes = h.groupby("ym").apply(lambda g: g.s.cov(g[Y]) / g.s.var())
            assert len(slopes) >= 12 and np.isfinite(slopes).all()
            for ym, g in v[v.ym.str.startswith(str(f.year))].groupby("ym"):
                old = prior.reindex(g.ts_code, fill_value=0).to_numpy()
                forced = prior.sum() - old.sum()
                w = weights(
                    slopes.mean() * z(g.RF3).to_numpy(),
                    old,
                    pd.factorize(g.l1_code)[0],
                    cost,
                )
                a = 1.0
                for _ in range(12):
                    delta = a * w - old
                    turnover = abs(delta).sum() + forced
                    a = 1 - 0.001 * turnover
                np.testing.assert_allclose(
                    a + 0.001 * (abs(a * w - old).sum() + forced), 1, atol=1e-11, rtol=0
                )
                r = g[Y].fillna(g[Y].median()).to_numpy()
                prior = pd.Series(w * (1 + r) / (1 + w @ r), index=g.ts_code)
                books.append(g[KEY].assign(weight=w, penalty=cost))
                rows.append(
                    {
                        "ym": ym,
                        "penalty": cost,
                        "beta": slopes.mean(),
                        "months": len(slopes),
                        "last_exit": h.t_exit.max(),
                        "gross": w @ r,
                        "net": a * (1 + w @ r) - 1,
                        "turnover": turnover,
                        "forced": forced,
                        "size": w @ g.size_z,
                        "max_weight": w.max(),
                        "effective_n": 1 / (w @ w),
                        "missing": w[g[Y].isna()].sum(),
                    }
                )
    pd.concat(books).to_parquet(dest / "weights.parquet")
    return pd.DataFrame(rows)


def performance(r):
    nav = np.r_[1, (1 + r).cumprod()]
    return nav[-1] ** (12 / len(r)) - 1, (nav / np.maximum.accumulate(nav) - 1).min()


def audit(v, book, flows, ic, bench):
    y = v.pivot(index="ym", columns="ts_code", values=Y)
    rows = []
    for (m, policy), b in book.groupby(["score", "policy"]):
        assets = np.zeros(y.shape[1])
        cash = 1.0
        prev = None
        f = flows[
            (flows.score == m)
            & (flows.policy == policy)
            & (flows.assumption == "median")
        ].set_index(["ym", "bps"])
        for ym, g in b.groupby("ym"):
            s = v[v.ym == ym].set_index("ts_code")
            ids = y.columns.get_indexer(g.ts_code)
            start = assets.sum() + cash
            h, cash, buy, sell = rebalance(assets, cash, ids, 0.001)
            r = y.loc[ym]
            assets = h * (1 + r.fillna(r.median()).to_numpy())
            t = f.loc[(ym, 10)]
            np.testing.assert_allclose(
                [assets.sum() + cash, (buy + sell).sum() / start], [t.nav, t.turnover]
            )
            sector = s.l1_code.value_counts(normalize=True)
            held = s.loc[g.ts_code]
            gap = (
                held.l1_code.value_counts(normalize=True).reindex(
                    sector.index, fill_value=0
                )
                - sector
            )
            gross = f.loc[(ym, 0), "ret"]
            rows.append(
                {
                    "ym": ym,
                    "score": m,
                    "policy": policy,
                    "ic": ic.loc[ym, m],
                    "persistence": s[m].corr(prev, method="spearman")
                    if prev is not None
                    else np.nan,
                    "retention": t.retention,
                    "buy": buy.sum() / start,
                    "sell": sell.sum() / start,
                    "turnover": t.turnover,
                    "fee": t.turnover * 0.001,
                    "gross": gross,
                    "net": t.ret,
                    "drag": gross - t.ret,
                    "active": t.ret - bench.loc[ym],
                    "sector_gap": abs(gap).sum() / 2,
                    "size": held.size_z.mean(),
                }
            )
            prev = s[m]
    return pd.DataFrame(rows)


def main(dest):
    if not dest.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private directory required")
    dest.mkdir()
    out = dest / "public"
    out.mkdir()
    p = panel(BASE)
    v = p.merge(
        pd.read_parquet(".private/models/eval01/scores.parquet"), on=KEY, validate="1:1"
    ).merge(
        pd.read_parquet(B / "scores.parquet")[KEY + ["RIDGE1"]], on=KEY, validate="1:1"
    )
    assert len(v) == 82228 and v.ym.max() == "202212" and v.l1_code.notna().all()
    v["size_z"] = v.groupby("ym").ln_mv.transform(z)
    ref = pd.read_csv(BASE / "refit/eval/base/ideal_monthly.csv", dtype={"ym": str})
    bench = (
        ref.query("score=='POOL_EW' and assumption=='median' and bps==10")
        .set_index("ym")
        .ret
    )
    opt = optimize(p, v, dest)
    opt["active"] = opt.net - opt.ym.map(bench)
    dump(opt, out, "penalty")
    risk = []
    for cost, q in opt.groupby("penalty"):
        net, dd = performance(q.net)
        risk.append(
            {
                "penalty": cost,
                "net": net,
                "drawdown": dd,
                "vol": q.net.std() * np.sqrt(12),
                "tracking_error": q.active.std() * np.sqrt(12),
                "information_ratio": q.active.mean() / q.active.std() * np.sqrt(12),
                "turnover": q.turnover.mean(),
                "size": q["size"].mean(),
                "effective_n": q.effective_n.mean(),
                "max_weight": q.max_weight.max(),
                "feasible": len(q),
            }
        )
    dump(pd.DataFrame(risk), out, "risk")
    contrasts = []
    annual = []
    checks = []
    for variant in ["raw", "neutral"]:
        if variant == "neutral":
            v[MODELS] = pd.concat([neutral(g) for _, g in v.groupby("ym")])
        ic = rank_ic(v, MODELS + ["RIDGE1"])
        sub = dest / variant
        sub.mkdir()
        book, f = portfolios(v, sub, sub)
        a = audit(v, book, f, ic, bench)
        dump(a, out, variant)
        for (model, policy), g in a.groupby(["score", "policy"]):
            for year, q in [("all", g), *g.groupby(g.ym.str[:4])]:
                net, dd = performance(q.net)
                annual.append(
                    dict(
                        variant=variant,
                        score=model,
                        policy=policy,
                        year=year,
                        ic=q.ic.mean(),
                        icir=q.ic.mean() / q.ic.std(),
                        positive=(q.ic > 0).sum(),
                        gross=performance(q.gross)[0],
                        net=net,
                        active=net - performance(q.ym.map(bench))[0],
                        drawdown=dd,
                        **q[
                            [
                                "sector_gap",
                                "size",
                                "persistence",
                                "retention",
                                "buy",
                                "sell",
                                "turnover",
                                "fee",
                                "drag",
                            ]
                        ].mean(),
                    )
                )
        if variant == "raw":
            before = a
            initial = book
            initial_scores = v[KEY + MODELS].copy()
            diffs = {"P1": ic.RIDGE3 - ic.RIDGE1, "P2": ic.RF3 - ic.RIDGE3}
            for (bp, scenario), q in f.groupby(["bps", "assumption"]):
                t = q.pivot(index="ym", columns=["score", "policy"], values="ret")
                rf = t["RF3", "standard"]
                for name, d in [
                    ("P3", rf - t["RIDGE3", "standard"]),
                    ("P4", t["RF3", "buffer"] - rf),
                ]:
                    contrasts.append(
                        dict(pair=name, bps=bp, assumption=scenario, **paired(d))
                    )
                    if bp == 10 and scenario == "median":
                        diffs[name] = d
            dump(pd.DataFrame(contrasts), out, "stress")
            d = pd.DataFrame(diffs)
            # Independent Spearman calculation from raw ranks, including ties.
            for ym, g in v.dropna(subset=[Y]).groupby("ym"):
                coeff = g[["RIDGE1", "RIDGE3", "RF3", Y]].corr(method="spearman")[Y]
                np.testing.assert_allclose(
                    d.loc[ym, ["P1", "P2"]], np.diff(coeff.iloc[:3]), atol=1e-11
                )
            dump(
                d.groupby(d.index.str[:4]).mean().rename_axis("year").reset_index(),
                out,
                "years",
            )
            expected = (
                pd.read_csv("output/report/provenance/contrasts.csv")
                .query("scenario=='corrected'")
                .set_index("pair")
            )
            np.testing.assert_allclose(d.mean(), expected.loc[d.columns, "mean"])
            dump(d.reset_index(), out, "primary")
            gap = a.set_index(["ym", "score", "policy"])[
                ["gross", "drag", "net", "turnover"]
            ]
            gap = gap.xs("buffer", level=2) - gap.xs("standard", level=2)
            np.testing.assert_allclose(gap.gross - gap.drag, gap.net, atol=1e-12)
            dump(gap.reset_index(), out, "buffer")
            for k in d:
                checks.append(dict(pair=k, **paired(d[k])))
            for key in ["net", "turnover"]:
                t = opt.pivot(index="ym", columns="penalty", values=key)
                checks.append(dict(pair="penalty_" + key, **paired(t[0.001] - t[0])))
        else:
            overlap = (
                book.merge(initial, on=KEY + ["score", "policy"], validate="1:1")
                .groupby(["ym", "score", "policy"])
                .size()
                / initial.groupby(["ym", "score", "policy"]).size()
            )
            rank = []
            for ym, g in v.groupby("ym"):
                for model in MODELS:
                    rank.append(
                        {
                            "ym": ym,
                            "score": model,
                            "correlation": g[model].corr(
                                initial_scores.loc[g.index, model], method="spearman"
                            ),
                            "overlap": overlap.loc[ym, model, "standard"],
                        }
                    )
            dump(pd.DataFrame(rank), out, "overlap")
            for model in MODELS:
                for key in ["ic", "net"]:

                    def path(data, model=model, key=key):
                        return data[
                            (data.score == model) & (data.policy == "standard")
                        ].set_index("ym")[key]

                    checks.append(
                        dict(
                            pair="neutral_" + model + "_" + key,
                            **paired(path(a) - path(before)),
                        )
                    )
    dump(pd.DataFrame(checks), out, "paired")
    dump(pd.DataFrame(annual), out, "annual")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
