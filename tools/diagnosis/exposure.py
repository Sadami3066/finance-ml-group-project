"""Two-order attribution of score controls and bottom-tail contribution."""

import numpy as np
import pandas as pd

from Code.forward_fit import KEY, Y, rank_ic
from Code.portfolio import rebalance
from tools.diagnosis.common import EVAL, ROOT, load
from tools.models.evaluate import MODELS, dump
from tools.models.tails import outcomes
from tools.study.full import neutral, z


def remove(g, control):
    if control == "both":
        return neutral(g)
    a = g[MODELS]
    if control == "industry":
        return z(a - a.groupby(g.l1_code).transform("mean"))
    if control != "size":
        raise ValueError(control)
    x = g.ln_mv - g.ln_mv.mean()
    return z(a - np.outer(x, x @ a / (x @ x)))


def allocate(raw, industry, size, both):
    industry_effect = ((industry - raw) + (both - size)) / 2
    size_effect = ((size - raw) + (both - industry)) / 2
    np.testing.assert_allclose(industry_effect + size_effect, both - raw, atol=1e-13)
    return industry_effect, size_effect


def path(v, kind):
    a = v.copy()
    if kind != "raw":
        a[MODELS] = pd.concat([remove(g, kind) for _, g in v.groupby("ym")])
    ic = rank_ic(a, MODELS)
    cols = pd.Index(sorted(a.ts_code.unique()))
    rows = []
    for m in MODELS:
        assets = np.zeros(len(cols))
        cash = 1.0
        for ym, g in a.groupby("ym"):
            h = g.sort_values([m, "ts_code"], ascending=[False, True]).head(
                int(np.ceil(len(g) / 5))
            )
            ids = cols.get_indexer(h.ts_code)
            pre = assets.sum() + cash
            pos, cash, buy, sell = rebalance(assets, cash, ids, 0.001)
            assets = pos.copy()
            assets[ids] *= 1 + h[Y].fillna(g[Y].median()).to_numpy()
            gap = h.l1_code.value_counts(normalize=True).sub(
                g.l1_code.value_counts(normalize=True), fill_value=0
            )
            rows.append(
                {
                    "control": kind,
                    "ym": ym,
                    "score": m,
                    "ic": ic.loc[ym, m],
                    "net": (assets.sum() + cash) / pre - 1,
                    "turnover": (buy + sell).sum() / pre,
                    "sector": gap.abs().sum() / 2,
                    "size": (h.ln_mv.mean() - g.ln_mv.mean()) / g.ln_mv.std(ddof=0),
                }
            )
    d = pd.DataFrame(rows).set_index(["score", "ym"]).sort_index()
    if kind in ("raw", "both"):
        src = "raw" if kind == "raw" else "neutral"
        old = (
            pd.read_csv(ROOT / f"study/{src}.csv", dtype={"ym": str})
            .query("policy=='standard'")
            .set_index(["score", "ym"])
            .sort_index()
        )
        np.testing.assert_allclose(
            d[["ic", "net", "turnover", "sector", "size"]],
            old[["ic", "net", "turnover", "sector_gap", "size"]],
            atol=1e-10,
        )
    return d


def split_tail(p, q, r, s):
    # p, q are shares. r, s are conditional means.
    frequency = (p - q) * (r + s) / 2
    severity = (r - s) * (p + q) / 2
    np.testing.assert_allclose(frequency + severity, p * r - q * s, atol=1e-14)
    return frequency, severity


def tails(v):
    book = pd.read_parquet(EVAL / "targets.parquet").query("policy=='standard'")
    y = v.groupby("ym")[Y]
    v = v.assign(
        bucket=outcomes(v), bottom5=y.rank() <= np.ceil(y.transform("count") * 0.05)
    )
    d = book.merge(
        v[KEY + [Y, "bucket", "bottom5"]], on=KEY, how="left", validate="m:1"
    ).dropna(subset=[Y])
    rows = []
    for (score, ym), g in d.groupby(["score", "ym"]):
        low = g.bucket == "low"
        r = g[Y]
        rows.append(
            {
                "score": score,
                "ym": ym,
                "known": len(g),
                "low": low.mean(),
                "conditional": r[low].mean(),
                "contribution": r[low].sum() / len(g),
                "loss": (r < 0).mean(),
                "loss_contribution": r.clip(upper=0).mean(),
                "bottom5": g.bottom5.mean(),
                "bottom5_contribution": r[g.bottom5].sum() / len(g),
            }
        )
    a = pd.DataFrame(rows)
    old = pd.read_csv(ROOT / "models/tails.csv").query("year=='all'").set_index("score")
    np.testing.assert_allclose(
        a.groupby("score").contribution.mean(),
        old.low_contribution.sort_index(),
        atol=1e-11,
    )
    b = a.set_index(["score", "ym"])
    parts = []
    for left, right in [("LAMBDA", "GB"), ("RF3", "RIDGE3"), ("GB", "EP")]:
        l = b.loc[left]
        r = b.loc[right]
        f, s = split_tail(l.low, r.low, l.conditional, r.conditional)
        parts.append(
            pd.DataFrame(
                {
                    "left": left,
                    "right": right,
                    "share": f,
                    "severity": s,
                    "total": l.contribution - r.contribution,
                }
            ).reset_index()
        )
    return a, pd.concat(parts)


def main():
    dest, _, v = load()
    paths = {k: path(v, k) for k in ["raw", "industry", "size", "both"]}
    data = pd.concat(paths.values()).reset_index()
    dump(data, dest, "controls")
    pieces = []
    for metric in ["ic", "net"]:
        i, s = allocate(*(d[metric] for d in paths.values()))
        pieces.append(
            pd.DataFrame(
                {"metric": metric, "industry": i, "size": s, "total": i + s}
            ).reset_index()
        )
    effects = pd.concat(pieces, ignore_index=True)
    dump(effects, dest, "effects")
    a, b = tails(v)
    dump(a, dest, "tails")
    dump(b, dest, "tail_split")
    print(
        effects.groupby(["score", "metric"])[["industry", "size", "total"]]
        .mean()
        .round(6)
    )
    print(b.groupby(["left", "right"])[["share", "severity", "total"]].mean())
    print(a.groupby("score")[["low", "loss", "bottom5", "loss_contribution"]].mean())


if __name__ == "__main__":
    main()
