"""Exploratory ideal fills only. No exchange, suspension or corporate-action ledger."""

import math

import numpy as np
import pandas as pd

from .models import MAIN
from .panel import Y

# Missing returns: impose named assumptions on the selected, unknown observations
# only. Never use these values to train a model, compute IC or rank stocks.
STRESS = {"down30": -0.30, "median": None, "up30": 0.30}


def select(ranking, old, buffer, fraction=0.2, retain=0.3):
    k = math.ceil(fraction * len(ranking))
    h = math.ceil(retain * len(ranking))
    kept = [code for code in ranking[:h] if code in old][:k] if buffer else []
    return list(dict.fromkeys(kept + ranking))[:k]


def rebalance(assets, cash, target, fee):
    """Amounts in units of initial NAV. Sell before buying and reserve purchase fees."""
    pre = assets.sum() + cash
    want = np.zeros_like(assets, dtype=float)
    want[target] = pre / len(target)
    sell = np.maximum(assets - want, 0)
    cash += sell.sum() * (1 - fee)
    gap = np.maximum(want - assets, 0)
    cost = gap.sum() * (1 + fee)
    buy = gap * min(1.0, cash / cost) if cost else gap
    cash -= buy.sum() * (1 + fee)
    holdings = assets - sell + buy
    paid = (sell.sum() + buy.sum()) * fee
    if cash < -1e-10 or not np.isclose(
        holdings.sum() + cash, pre - paid, rtol=1e-10, atol=1e-12
    ):
        raise ValueError("Failed self financing check")
    return holdings, max(cash, 0.0), buy, sell


def targets(v, cfg):
    if v.duplicated(["ym", "ts_code"]).any():
        raise ValueError("Duplicate portfolio keys")
    result = []
    for score in MAIN + ["POOL_EW"]:
        for policy in ["standard"] if score == "POOL_EW" else ["standard", "buffer"]:
            old = set()
            for ym, g in v.groupby("ym"):
                if score == "POOL_EW":
                    codes = sorted(g.ts_code)
                else:
                    if g[score].nunique() < 2 or not np.isfinite(g[score]).all():
                        raise ValueError("No valid ranking. Stop this exploratory run.")
                    order = g.sort_values(
                        [score, "ts_code"], ascending=[False, True]
                    ).ts_code.tolist()
                    codes = select(
                        order,
                        old,
                        policy == "buffer",
                        cfg["selection_fraction"],
                        cfg["buffer_retention_fraction"],
                    )
                result.append(
                    pd.DataFrame(
                        {"ym": ym, "score": score, "policy": policy, "ts_code": codes}
                    )
                )
                old = set(
                    codes
                )  # ideal fills, all positions have strictly positive value
    return pd.concat(result, ignore_index=True)


def simulate(v, cfg, out):
    t = targets(v, cfg["portfolio"])
    t.to_parquet(out / "ideal_targets.parquet", index=False)
    y = v.pivot(index="ym", columns="ts_code", values=Y)
    if (
        y.index.tolist()
        != pd.period_range("2020-01", "2022-12", freq="M").strftime("%Y%m").tolist()
    ):
        raise ValueError("Incomplete validation calendar")
    rows = []
    traces = []
    for (score, policy), book in t.groupby(["score", "policy"]):
        months = []
        for ym, g in book.groupby("ym"):
            ids = y.columns.get_indexer(g.ts_code)
            if (ids < 0).any():
                raise ValueError("Unknown security")
            values = y.loc[ym].to_numpy()[ids]
            months.append((ym, ids, values, np.nanmedian(y.loc[ym])))
        for bps in cfg["costs"]["cost_bps_grid"]:
            for assumption, shock in STRESS.items():
                assets, cash = np.zeros(y.shape[1]), 1.0
                for ym, ids, values, median in months:
                    pre = assets.sum() + cash
                    hold, cash, buy, sell = rebalance(assets, cash, ids, bps / 10000)
                    if np.count_nonzero(hold) != len(ids) or (hold[ids] <= 0).any():
                        raise ValueError("Invalid ideal holdings")
                    missing = np.isnan(values)
                    stressed = np.where(
                        missing, median if shock is None else shock, values
                    )
                    if not np.isfinite(stressed).all() or (stressed <= -1).any():
                        raise ValueError("Bad scenario")
                    assets = np.zeros_like(hold)
                    assets[ids] = hold[ids] * (1 + stressed)
                    end = assets.sum() + cash
                    turnover = (buy.sum() + sell.sum()) / pre
                    rows.append(
                        {
                            "ym": ym,
                            "score": score,
                            "policy": policy,
                            "bps": bps,
                            "assumption": assumption,
                            "count": len(ids),
                            "missing": int(missing.sum()),
                            "unknown_weight": hold[ids][missing].sum() / pre,
                            "buys": buy.sum() / pre,
                            "sells": sell.sum() / pre,
                            "turnover": turnover,
                            "cost": turnover * bps / 10000,
                            "cash": cash,
                            "nav": end,
                            "ret": end / pre - 1,
                        }
                    )
                    if (
                        assumption == "median"
                        and bps == cfg["costs"]["primary_cost_bps"]
                    ):
                        active = (buy + sell + hold) > 0
                        traces.append(
                            pd.DataFrame(
                                {
                                    "ym": ym,
                                    "score": score,
                                    "policy": policy,
                                    "ts_code": y.columns[active],
                                    "buy": buy[active],
                                    "sell": sell[active],
                                    "post": hold[active],
                                    "end": assets[active],
                                }
                            )
                        )
    pd.concat(traces, ignore_index=True).to_parquet(
        out / "ideal_trades_median_10bp.parquet", index=False
    )
    r = pd.DataFrame(rows)
    r.to_csv(out / "ideal_monthly.csv", index=False)
    by = ["score", "policy", "bps", "assumption"]
    s = r.groupby(by).agg(
        months=("ym", "size"),
        missing=("missing", "sum"),
        monthly_turnover=("turnover", "mean"),
        mean_return=("ret", "mean"),
        nav=("nav", "last"),
    )
    s["cagr"] = s.nav ** (12 / s.months) - 1
    s["volatility"] = r.groupby(by).ret.std() * np.sqrt(12)
    s["max_drawdown"] = r.groupby(by).nav.apply(
        lambda n: (n / n.cummax().clip(lower=1) - 1).min()
    )
    s.to_csv(out / "ideal_summary.csv")
    return s.reset_index()
