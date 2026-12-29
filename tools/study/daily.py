"""Small historical cohort. No execution assumptions for missing opens."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from Code.forward_fit import X, Y, rank_ic
from Code.portfolio import rebalance
from tools.models.evaluate import dump
from tools.models.fit import BASE, panel
from tools.study.full import z

EXTRA = ["vol", "reversal", "turn", "illiquidity"]


def features(d):
    ok = (d.tradestatus == 1) & (d.volume > 0) & (d.amount > 0)
    r = d.close.where(ok).pct_change(fill_method=None)

    def roll(x):
        return x.where(ok).rolling(20, min_periods=16)

    return pd.DataFrame(
        {
            "open": d.open.where(ok & (d.open > 0)),
            "vol": roll(r).std(),
            "reversal": 1 - (1 + r).rolling(5).apply(np.prod, raw=True),
            "turn": roll(d.turn).mean(),
            "illiquidity": roll(r.abs() / d.amount.where(ok)).mean(),
            "amount": roll(d.amount).mean(),
        }
    )


def load(root):
    meta = json.loads((root / "manifest.json").read_text(encoding="utf-8"))

    def read(name):
        path = root / (name + ".csv")
        if hashlib.sha256(path.read_bytes()).hexdigest() != meta[name]["sha256"]:
            raise ValueError(name)
        return pd.read_csv(path)

    c = read("calendar")
    dates = pd.DatetimeIndex(c.calendar_date[c.is_trading_day == 1], name="date")
    codes = (root / "sample.txt").read_text(encoding="utf-8").splitlines()
    assert len(set(codes)) == 60 and dates.max() == pd.Timestamp("20230201")
    # Reuse the same 45 observations even if the source later returns all 60.
    received = [codes[i] for i in [*range(40), 40, 42, 43, 44, 45]]
    if not set(received).issubset(meta):
        raise ValueError("Archived sample incomplete")
    fingerprint = hashlib.sha256("\n".join(received).encode()).hexdigest()
    if (
        fingerprint
        != "9ffad7a291ef90bddf53bd3490bb69d68a5d4a0951b60f1f59481f223754375f"
    ):
        raise ValueError("Unexpected partial cohort")
    parts = []
    for code in received:
        d = read(code)
        assert d.code.eq(code).all() and d.adjustflag.eq(1).all()
        d["date"] = pd.to_datetime(d.date)
        parts.append(
            features(d.set_index("date").reindex(dates)).assign(
                ts_code=code[3:] + "." + code[:2].upper()
            )
        )
    return pd.concat(parts).reset_index()


def fit(d, cols, name, logs):
    parts = []
    for year in range(2020, 2023):
        va = d[d.date.dt.year == year].copy()
        at = va.date.min()
        past = d[d.date < at]
        tr = past[(past.end < at) & past[Y].notna()]
        assert (
            tr.date.dt.to_period("M").nunique() >= 18
            and tr.end.max() < at
            and va.date.max().year <= 2022
        )
        w = 1 / (tr.date.nunique() * tr.groupby("date").date.transform("size"))
        m = Ridge(alpha=10).fit(tr[cols], tr[Y], sample_weight=w)
        va["score"] = m.predict(va[cols])
        logs.append(
            {
                "run": name,
                "year": year,
                "first": at,
                "last_exit": tr.end.max(),
                "train": len(tr),
                "purged": (past.end >= at).sum(),
                "dates": tr.date.nunique(),
                "test": len(va),
            }
        )
        parts.append(va)
    return pd.concat(parts).sort_values(
        ["date", "score", "ts_code"], ascending=[True, False, True]
    )


def targets(d):
    g = d.groupby("date")
    return d[g.cumcount() < np.ceil(g.date.transform("size") * 0.2)]


def summary(d, name):
    a = d.groupby("date")[Y].agg(pool="size", observed="count")
    h = targets(d).groupby("date")[Y].agg(picks="size", known="count", gross="mean")
    a = a.join(h)
    a["ic"] = rank_ic(d.assign(ym=d.date), ["score"]).score.where(a.observed >= 5)
    a["thin"] = (a.observed < 5).astype(int)
    a["dates"] = 1
    a["valid"] = a.ic.notna().astype(int)
    return (
        a.groupby(a.index.strftime("%Y%m"))
        .agg({k: "sum" if k in ["dates", "valid", "thin"] else "mean" for k in a})
        .rename_axis("ym")
        .reset_index()
        .assign(run=name)
    )


def price_at(opens, dates, stocks, offset):
    i = opens.index.get_indexer(dates)
    j = opens.columns.get_indexer(stocks)
    if min(i) < 0 or min(j) < 0:
        raise ValueError("Outside calendar or cohort")
    values = opens.to_numpy()[np.minimum(i + offset, len(opens) - 1), j]
    return np.where(i + offset < len(opens), values, np.nan)


def execution(d, opens):
    a = targets(d).copy()
    for k in range(3):
        a[str(k)] = (
            price_at(opens, a.t_exit, a.ts_code, k)
            / price_at(opens, a.t_enter, a.ts_code, k)
            - 1
        )
    a["split"] = a[["0", "1", "2"]].mean(axis=1, skipna=False)
    a["one"] = a["0"].where(a.split.notna())
    return (
        a.groupby("ym")
        .agg(
            targets=("score", "size"),
            available=("0", "count"),
            common=("one", "count"),
            single=("one", "mean"),
            staged=("split", "mean"),
        )
        .reset_index()
    )


def schedule(p, opens):
    cal = opens.index
    t = pd.DataFrame(
        {
            "date": cal,
            "entry": cal.to_series().shift(-1).values,
            "end": cal.to_series().shift(-21).values,
        }
    )
    t["week"] = t.date.dt.to_period("W-FRI")
    t["weekly"] = ~t.week.duplicated(keep="last")
    t = t[(t.date >= p.t_signal.min()) & (t.date <= p.t_signal.max())]
    t = pd.merge_asof(
        t,
        p[["t_signal"]].drop_duplicates().sort_values("t_signal"),
        left_on="date",
        right_on="t_signal",
    )
    t["monthly"] = t.date == t.t_signal
    a = t.merge(p[["t_signal", "ts_code", *X]], on="t_signal")
    assert (a.t_signal <= a.date).all() and not a.duplicated(["date", "ts_code"]).any()
    a[Y] = (
        price_at(opens, a.date, a.ts_code, 21) / price_at(opens, a.date, a.ts_code, 1)
        - 1
    )
    return a


def replay(v, name):
    returns = v.pivot(index="date", columns="ts_code", values=Y)
    cash = 1.0
    assets = np.zeros(returns.shape[1])
    rows = []
    for dt, g in targets(v).groupby("date"):
        ids = returns.columns.get_indexer(g.ts_code)
        r = returns.loc[dt]
        start = cash + assets.sum()
        h, cash, buy, sell = rebalance(assets, cash, ids, 0.001)
        assets = h * (1 + r.fillna(r.median()).to_numpy())
        rows.append(
            {
                "run": name,
                "ym": dt.strftime("%Y%m"),
                "net": (cash + assets.sum()) / start - 1,
                "turnover": (buy + sell).sum() / start,
                "missing": g[Y].isna().sum(),
            }
        )
    return pd.DataFrame(rows)


def common(results):
    rows = []
    for names in (
        [
            "pool_base",
            "sample_base",
            "sample_risk",
            "sample_liquidity",
            "liquid_base",
            "liquid_risk",
            "liquid_liquidity",
        ],
        ["monthly", "weekly", "daily"],
    ):
        p = results[results.run.isin(names)]
        months = p.dropna(subset=["ic", "gross"]).groupby("ym").run.nunique()
        keep = months[months == len(names)].index
        for name, g in p[p.ym.isin(keep)].groupby("run"):
            rows.append(
                {
                    "run": name,
                    "first": keep.min(),
                    "last": keep.max(),
                    "months": len(keep),
                    "dates": g.dates.sum(),
                    "mean_pool": g.pool.mean(),
                    "ic": g.ic.mean(),
                    "gross": g.gross.mean(),
                    "coverage": g.known.sum() / g.picks.sum(),
                }
            )
    return pd.DataFrame(rows)


def block_difference(diff):
    """Descriptive monthly uncertainty, including samples shorter than 36."""
    d = diff.dropna().sort_index()
    row = {
        "months": len(d),
        "mean": d.mean(),
        "wins": (d > 0).sum(),
        "low": np.nan,
        "high": np.nan,
    }
    if len(d) < 12 or not np.all(np.diff(pd.PeriodIndex(d.index, freq="M").asi8) == 1):
        return row
    rng = np.random.default_rng(42)
    starts = rng.integers(0, len(d) - 5, size=(2000, (len(d) + 5) // 6))
    ix = (starts[:, :, None] + np.arange(6)).reshape(2000, -1)[:, : len(d)]
    row["low"], row["high"] = np.quantile(d.to_numpy()[ix].mean(axis=1), [0.025, 0.975])
    return row


def paired_diagnostics(results, exe, trade):
    rows = []

    def pair(a, b, m, table):
        rows.append(
            dict(left=a, right=b, metric=m, **block_difference(table[a] - table[b]))
        )

    for names in [
        ["monthly", "weekly", "daily"],
        [
            "pool_base",
            "sample_base",
            "sample_risk",
            "sample_liquidity",
            "liquid_base",
            "liquid_risk",
            "liquid_liquidity",
        ],
    ]:
        p = results[results.run.isin(names)]
        months = p.dropna(subset=["ic", "gross"]).groupby("ym").run.nunique()
        keep = months[months == len(names)].index
        for metric in (
            ["ic", "gross"]
            if names[0] == "monthly"
            else ["ic", "gross", "net", "turnover"]
        ):
            source = trade if metric in ["net", "turnover"] else p
            table = source.pivot(index="ym", columns="run", values=metric).loc[keep]
            for key in names[1:]:
                ref = (
                    names[0]
                    if key == "sample_base" or names[0] == "monthly"
                    else (
                        "sample_base"
                        if key == "liquid_base"
                        else key.split("_")[0] + "_base"
                    )
                )
                pair(key, ref, metric, table)
    pair("staged", "single", "gross", exe.set_index("ym"))
    return pd.DataFrame(rows)


def main(dest):
    if not dest.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Private directory required")
    dest.mkdir()
    out = dest / "public"
    out.mkdir()
    p = panel(BASE).query("ym >= '201602'").copy()
    daily = load(dest.parent / "daily")
    opens = daily.pivot(index="date", columns="ts_code", values="open")
    p["date"] = p.t_signal
    p["end"] = p.t_exit
    small = p[p.ts_code.isin(opens.columns)]
    a = small.merge(daily, on=["date", "ts_code"], validate="1:1").dropna(
        subset=EXTRA + ["amount"]
    )
    liquid = a[a.groupby("ym").amount.rank(pct=True) > 0.2]
    logs = []
    tables = []
    pred = []
    trade = []
    for scope, b in [("pool", p), ("sample", a), ("liquid", liquid)]:
        b = b.copy()
        groups = {"base": []}
        if scope != "pool":
            b[EXTRA] = b.groupby("ym")[EXTRA].transform(
                lambda x: z(x.clip(x.quantile(0.01), x.quantile(0.99)))
            )
            groups.update(risk=EXTRA[:2], liquidity=EXTRA[2:])
        for key, cols in groups.items():
            name = scope + "_" + key
            v = fit(b, X + cols, name, logs)
            tables.append(summary(v, name))
            trade.append(replay(v, name))
            pred.append(v[["date", "ts_code", "score", Y]].assign(run=name))
            if name == "sample_base":
                exe = execution(v, opens)
                dump(exe, out, "execution")
    s = schedule(small, opens)
    for key in ["monthly", "weekly", "daily"]:
        v = fit(s if key == "daily" else s[s[key]], X, key, logs)
        tables.append(summary(v, key))
        pred.append(v[["date", "ts_code", "score", Y]].assign(run=key))
    results = pd.concat(tables, ignore_index=True)
    assert results.groupby("run").ym.nunique().eq(36).all()
    dump(results, out, "daily")
    dump(common(results), out, "common")
    dump(paired_diagnostics(results, exe, pd.concat(trade)), out, "daily_pairs")
    dump(pd.concat(trade), out, "factor_trades")
    dump(pd.DataFrame(logs), out, "folds")
    dump(
        pd.concat(
            [
                b.groupby("ym").size().rename(k)
                for k, b in [
                    ("pool", p),
                    ("cohort", small),
                    ("complete", a),
                    ("liquid", liquid),
                ]
            ],
            axis=1,
        ).reset_index(),
        out,
        "coverage",
    )
    pd.concat(pred).to_parquet(dest / "scores.parquet")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
