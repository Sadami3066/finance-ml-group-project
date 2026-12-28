"""Evaluate saved scores. Net returns are ideal-fill scenarios only."""

import numpy as np
import pandas as pd

from Code.forward_eval import paired, replay
from Code.forward_fit import KEY, Y, rank_ic
from Code.inference import primary_statistics
from tools.forward.data import F, L
from tools.models.evaluate import dump, portfolios
from tools.study.cross_controls import residual


def stats(d):
    return {**paired(d), **d.groupby(d.index.str[:4]).mean().to_dict()}


def quintiles(v):
    x = v.groupby("ym").total_mv.rank(method="first") - 1
    return (5 * x // v.groupby("ym").ym.transform("size")).astype(int)


def styles(v, out, extended=False):
    v = v.copy()
    v["ln_mv"] = np.log(v.total_mv)
    v["bucket"] = quintiles(v)
    cols = (
        ["EP", "R7", "RF7", "GB7", "LM7"]
        if not extended
        else ["EP", "R7", "GB7", "R9F", "R9L", "R11", "GB9F", "GB9L", "GB11"]
    )
    rows = []
    for mode in ("raw", "within", "exclude_small", "neutral"):
        d = v[v.bucket != 0].copy() if mode == "exclude_small" else v.copy()
        if mode == "neutral":
            d[cols] = pd.concat([residual(g, cols) for _, g in d.groupby("ym")])
        if mode == "within":
            ic = (
                pd.concat([rank_ic(g, cols) for _, g in d.groupby("bucket")])
                .groupby(level=0)
                .mean()
            )
            # Exact quotas per quintile. Composite score orders eligible names first.
            by = d.groupby(["ym", "bucket"])
            k = np.ceil(by.ym.transform("size") * 0.2)
            for c in cols:
                d[c] = k - by[c].rank(ascending=False, method="first")
        else:
            ic = rank_ic(d, cols)
        for c in cols:
            if mode == "within":
                path = quota(d, c)
            else:
                path = replay(d, c)
            rows.append(path.assign(mode=mode, score=c, ic=ic[c]).reset_index())
    paths = pd.concat(rows, ignore_index=True)
    dump(paths, out, "extra_styles" if extended else "styles")
    return paths


def quota(d, c):
    from Code.portfolio import rebalance

    ids = pd.Index(sorted(d.ts_code.unique()))
    cash, assets = 1.0, np.zeros(len(ids))
    rows = []
    for ym, g in d.groupby("ym"):
        chosen = g[g[c] >= 0]
        i = ids.get_indexer(chosen.ts_code)
        pre = assets.sum() + cash
        assets, cash, buy, sell = rebalance(assets, cash, i, 0.001)
        assets[i] *= 1 + chosen[Y].fillna(g[Y].median()).to_numpy()
        nav = assets.sum() + cash
        rows.append(
            {
                "ym": ym,
                "ret": nav / pre - 1,
                "nav": nav,
                "turnover": (buy + sell).sum() / pre,
            }
        )
    return pd.DataFrame(rows).set_index("ym")


def summarize(paths, out, name):
    rows = []
    for (mode, score), g in paths.groupby(["mode", "score"]):
        r = g.set_index("ym")
        if (
            len(r) != 36
            or r.index.nunique() != 36
            or not np.isfinite(r[["ret", "nav"]]).all(axis=None)
        ):
            raise ValueError("Incomplete path")
        rows.append(
            {
                "mode": mode,
                "score": score,
                "ic": r.ic.mean(),
                "turnover": r.turnover.mean(),
                "net": r.nav.iloc[-1] ** (1 / 3) - 1,
                "drawdown": (r.nav / r.nav.cummax().clip(lower=1) - 1).min(),
            }
        )
    dump(pd.DataFrame(rows), out, name)


def compare(paths, pairs):
    rows = []
    for mode, a, b in pairs:
        for metric in ["ic", "ret"]:
            s = paths[paths["mode"] == mode].pivot(
                index="ym", columns="score", values=metric
            )
            rows.append(
                {
                    "mode": mode,
                    "left": a,
                    "right": b,
                    "metric": metric,
                    **stats(s[a] - s[b]),
                }
            )
    return rows


def evaluate(root, first):
    out = root / "public"
    raw = pd.read_parquet(root / "panel.parquet")
    p = raw[raw.ym >= str(first) + "01"].reset_index(drop=True)
    if p.ym.max() != str(first + 2) + "12":
        raise ValueError("Horizon")
    sub = p.dropna(subset=F + L).reset_index(drop=True)
    coverage = p.assign(
        known=p[Y].notna(),
        fund=p[F].notna().all(axis=1),
        liquid=p[L].notna().all(axis=1),
        revision=p.updated.isna() | (p.updated >= p.t_signal),
        extra_revision=p.extra_updated.isna() | (p.extra_updated >= p.t_signal),
    )
    table = coverage.groupby("ym")[
        ["known", "fund", "liquid", "revision", "extra_revision"]
    ].sum()
    table["pool"] = p.groupby("ym").size()
    table["extra"] = sub.groupby("ym").size()
    table["extra_known"] = sub.groupby("ym")[Y].count()
    dump(table.reset_index(), out, "sample")
    for label, v in [("core", p), ("extra", sub)]:
        scores = pd.read_parquet(root / f"{label}.parquet")
        pd.testing.assert_frame_equal(v[KEY], scores[KEY])
        cols = scores.columns.difference(KEY).tolist()
        v[cols] = scores[cols]
        ic = rank_ic(v, cols)
        if not np.isfinite(ic).all(axis=None):
            raise ValueError("Invalid IC")
        if label == "core":
            v["POOL"] = 0.0
            # All names, in code order, are held for the equal-weight reference.
            _, flows = portfolios(v, root, out, models=cols, include_pool=True)
            net = flows.query("bps==10 and assumption=='median'")
            paths = net.rename(columns={"policy": "mode"}).merge(
                ic.reset_index().melt(id_vars="ym", var_name="score", value_name="ic"),
                on=["ym", "score"],
                how="left",
            )
            dump(paths, out, "core_monthly")
            summarize(paths, out, "core_summary")
            r = net.pivot(index="ym", columns=["score", "policy"], values="ret")
            diff = pd.DataFrame(
                {
                    "P1": ic.R3 - ic.R1,
                    "P2": ic.RF3 - ic.R3,
                    "P3_sim": r["RF3", "standard"] - r["R3", "standard"],
                    "P4_sim": r["RF3", "buffer"] - r["RF3", "standard"],
                }
            )
            dump(diff.reset_index(), out, "differences")
            dump(
                pd.DataFrame([{"pair": c, **stats(diff[c])} for c in diff]),
                out,
                "paired",
            )
            if first == 2023:
                calendar = pd.period_range("2023-01", "2025-12", freq="M")
                formal = diff[["P1", "P2"]].copy()
                formal.index = pd.to_datetime(formal.index, format="%Y%m").to_period(
                    "M"
                )
                dump(
                    primary_statistics(formal, calendar).reset_index(), out, "inference"
                )
            style = styles(v, out)
            summarize(style, out, "style_summary")
            pairs = compare(
                style,
                [
                    (m, c, "EP")
                    for m in style["mode"].unique()
                    for c in ("GB7", "RF7", "R7", "LM7")
                ],
            )
            pairs += compare(
                paths, [("buffer", c, "EP") for c in ("GB7", "RF7", "R7", "LM7")]
            )
            dump(pd.DataFrame(pairs), out, "style_pairs")
        else:
            pieces = [
                replay(v, c).assign(mode="subset", score=c, ic=ic[c]).reset_index()
                for c in cols
            ]
            for c in ("R7", "GB7"):
                pieces.append(
                    style[(style["mode"] == "raw") & (style.score == c)].assign(
                        mode="subset", score=c + "_all"
                    )
                )
            paths = pd.concat(pieces, ignore_index=True)
            dump(paths, out, "extra_monthly")
            summarize(paths, out, "extra_summary")
            pairs = [
                ("subset", m + a, m + b)
                for m in ("GB", "R")
                for a, b in [
                    ("7", "7_all"),
                    ("9F", "7"),
                    ("9L", "7"),
                    ("11", "7"),
                    ("11", "9F"),
                    ("11", "9L"),
                ]
            ]
            dump(pd.DataFrame(compare(paths, pairs)), out, "extra_pairs")
            ext = styles(v, out, True)
            summarize(ext, out, "extra_style_summary")
            pairs = [
                (mode, m + suffix, m + "7")
                for mode in ext["mode"].unique()
                for m in ("R", "GB")
                for suffix in ("9L", "9F", "11")
            ]
            dump(pd.DataFrame(compare(ext, pairs)), out, "extra_style_pairs")
