"""Read-only ex-post financial diagnostics on frozen 015 development and holdout runs.

Never modifies frozen inputs or refits any model. All public tables are aggregate-only.
"""

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, spearmanr, t as student_t

from Code.forward_eval import paired
from Code.forward_fit import KEY, SPEC, Y, rank_ic
from Code.portfolio import STRESS, select
from tools.forward.data import standardize
from tools.forward.eval import quintiles, quota, replay
from tools.forward.score import split
from tools.study.cross_controls import residual

MODELS = ["EP", "R1", "EQ3", "R3", "RF3", "R7", "RF7", "GB7"]
R2_MODELS = ["R1", "R3", "RF3", "R7", "RF7", "GB7"]
FOCUS_MODELS = ["EP", "R3", "RF3", "R7", "RF7", "GB7"]
COST_GRID = SPEC["costs"]["cost_bps_grid"]
PRIMARY_BPS = SPEC["costs"]["primary_cost_bps"]
SELECT_FRAC = SPEC["portfolio"]["selection_fraction"]


def rebalance_weighted(assets, cash, target, weights, fee):
    """Self-financing weighted rebalance. Sell before buying and reserve purchase fees."""
    if len(target) == 0 or len(target) != len(weights):
        raise ValueError("Invalid target weights")
    w = np.asarray(weights, dtype=float)
    if not np.isfinite(w).all() or (w <= 0).any() or not np.isclose(w.sum(), 1.0, atol=1e-10):
        raise ValueError("Target weights must be strictly positive and sum to 1")
    pre = assets.sum() + cash
    want = np.zeros_like(assets, dtype=float)
    want[target] = pre * w
    sell = np.maximum(assets - want, 0.0)
    cash += sell.sum() * (1.0 - fee)
    gap = np.maximum(want - assets, 0.0)
    cost = gap.sum() * (1.0 + fee)
    buy = gap * min(1.0, cash / cost) if cost else gap
    cash -= buy.sum() * (1.0 + fee)
    holdings = assets - sell + buy
    paid = (sell.sum() + buy.sum()) * fee
    if cash < -1e-10 or not np.isclose(
        holdings.sum() + cash, pre - paid, rtol=1e-10, atol=1e-12
    ):
        raise ValueError("Failed self-financing check")
    return holdings, max(cash, 0.0), buy, sell


def simulate_weighted(v, score, weight_mode, bps, assumption="median"):
    """Simulate monthly ordinary top-20% (or POOL) portfolio under EW or VW weighting."""
    if weight_mode not in ("EW", "VW"):
        raise ValueError("Unknown weight_mode")
    shock = STRESS[assumption]
    ids = pd.Index(sorted(v.ts_code.unique()))
    assets, cash = np.zeros(len(ids)), 1.0
    rows = []
    for ym, g in v.groupby("ym", sort=True):
        if score == "POOL":
            chosen = g.sort_values("ts_code")
        else:
            ranked = g.sort_values([score, "ts_code"], ascending=[False, True])
            kept = select(ranked.ts_code.tolist(), set(), False, SELECT_FRAC)
            chosen = ranked.set_index("ts_code").loc[kept].reset_index()
        idx = ids.get_indexer(chosen.ts_code)
        if weight_mode == "EW":
            tw = np.full(len(idx), 1.0 / len(idx))
        else:
            mv = chosen.total_mv.to_numpy(dtype=float)
            tw = mv / mv.sum()
        pre = assets.sum() + cash
        hold, cash, buy, sell = rebalance_weighted(assets, cash, idx, tw, bps / 10000.0)
        vals = chosen[Y].to_numpy(dtype=float)
        missing = np.isnan(vals)
        med = float(np.nanmedian(g[Y].to_numpy(dtype=float)))
        stressed = np.where(missing, med if shock is None else shock, vals)
        if not np.isfinite(stressed).all() or (stressed <= -1.0).any():
            raise ValueError("Invalid stressed return")
        assets = np.zeros_like(hold)
        assets[idx] = hold[idx] * (1.0 + stressed)
        end = assets.sum() + cash
        turnover = (buy.sum() + sell.sum()) / pre
        rows.append(
            {
                "ym": ym,
                "score": score,
                "weight": weight_mode,
                "bps": bps,
                "assumption": assumption,
                "count": len(idx),
                "missing": int(missing.sum()),
                "turnover": turnover,
                "cost": turnover * bps / 10000.0,
                "nav": end,
                "ret": end / pre - 1.0,
            }
        )
    return pd.DataFrame(rows)


def summarize_path(df, bench_ret=None):
    """Compute annualized return, vol, return/vol ratio, drawdown, and active IR."""
    r = df.ret.to_numpy(dtype=float)
    nav = df.nav.to_numpy(dtype=float)
    n = len(r)
    cagr = float(nav[-1] ** (12.0 / n) - 1.0)
    mean_ret = float(r.mean())
    std = float(r.std(ddof=1))
    vol = std * math.sqrt(12.0)
    ret_vol = (mean_ret / std * math.sqrt(12.0)) if std > 0 else np.nan
    dd = float((nav / np.maximum(np.maximum.accumulate(nav), 1.0) - 1.0).min())
    out = {
        "months": n,
        "cagr": cagr,
        "mean_ret": mean_ret,
        "vol": vol,
        "ret_vol_ratio": ret_vol,
        "turnover": float(df.turnover.mean()),
        "drawdown": dd,
        "missing": int(df.missing.sum()),
    }
    if bench_ret is not None:
        active = r - np.asarray(bench_ret, dtype=float)
        a_std = float(active.std(ddof=1))
        out["active_mean"] = float(active.mean())
        out["tracking_error"] = a_std * math.sqrt(12.0)
        out["ir"] = (float(active.mean()) / a_std * math.sqrt(12.0)) if a_std > 0 else np.nan
    else:
        out["active_mean"] = np.nan
        out["tracking_error"] = np.nan
        out["ir"] = np.nan
    return out


def build_panel_factors(v):
    """Construct leak-free in-panel monthly MKT, SMB, and VMG factors (VW and EW)."""
    rows = []
    for ym, g in v.groupby("ym", sort=True):
        n = len(g)
        q30 = math.ceil(0.30 * n)
        # Determine membership strictly on signal-date common pool before checking labels.
        by_mv = g.sort_values(["total_mv", "ts_code"], ascending=[True, True])
        small = by_mv.iloc[:q30].dropna(subset=[Y])
        big = by_mv.iloc[-q30:].dropna(subset=[Y])
        by_ep = g.sort_values(["ep_neutral_z", "ts_code"], ascending=[False, True])
        value = by_ep.iloc[:q30].dropna(subset=[Y])
        growth = by_ep.iloc[-q30:].dropna(subset=[Y])
        obs = g.dropna(subset=[Y])

        def ew(df):
            return float(df[Y].mean())

        def vw(df):
            w = df.total_mv.to_numpy(dtype=float)
            return float(np.average(df[Y].to_numpy(dtype=float), weights=w))

        rows.append(
            {
                "ym": ym,
                "pool": n,
                "observed": len(obs),
                "mkt_vw": vw(obs),
                "smb_vw": vw(small) - vw(big),
                "vmg_vw": vw(value) - vw(growth),
                "mkt_ew": ew(obs),
                "smb_ew": ew(small) - ew(big),
                "vmg_ew": ew(value) - ew(growth),
            }
        )
    return pd.DataFrame(rows)


def hac_ols(y, X, lags=4):
    """OLS with Bartlett-kernel Newey-West HAC covariance (no small-sample scaling)."""
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    n, k = X.shape
    if n <= k or not np.isfinite(y).all() or not np.isfinite(X).all():
        raise ValueError("Invalid regression inputs")
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ (X.T @ y)
    resid = y - X @ beta
    g = X * resid[:, None]
    omega = g.T @ g
    for lag in range(1, lags + 1):
        w = 1.0 - lag / (lags + 1.0)
        cross = g[lag:].T @ g[:-lag]
        omega += w * (cross + cross.T)
    cov = xtx_inv @ omega @ xtx_inv
    se = np.sqrt(np.diag(cov))
    if not np.isfinite(se).all() or (se <= 0).any():
        raise ValueError("Invalid HAC standard error")
    t_stat = beta / se
    p_norm = 2.0 * norm.sf(np.abs(t_stat))
    p_t = 2.0 * student_t.sf(np.abs(t_stat), df=n - k)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float((resid**2).sum()) / ss_tot if ss_tot > 0 else np.nan
    return {
        "beta": beta,
        "se": se,
        "t": t_stat,
        "p_norm": p_norm,
        "p_t": p_t,
        "r2": r2,
    }


def run_factor_regressions(monthly, factors, period):
    """Run unconstrained 3-factor and zero-cost active-return HAC(4) regressions."""
    f = factors.set_index("ym")
    rows = []
    for weight in ("EW", "VW"):
        for bps in (0, PRIMARY_BPS):
            for factor_set in ("VW", "EW"):
                mkt = f[f"mkt_{factor_set.lower()}"].to_numpy()
                smb = f[f"smb_{factor_set.lower()}"].to_numpy()
                vmg = f[f"vmg_{factor_set.lower()}"].to_numpy()
                for score in MODELS:
                    s = monthly[
                        (monthly.score == score)
                        & (monthly.weight == weight)
                        & (monthly.bps == bps)
                        & (monthly.assumption == "median")
                    ].set_index("ym").reindex(f.index)
                    y = s.ret.to_numpy(dtype=float)
                    # Spec 1: unconstrained 3-factor r_p = a + b_mkt MKT + b_smb SMB + b_vmg VMG
                    X3 = np.column_stack([np.ones(len(y)), mkt, smb, vmg])
                    res3 = hac_ols(y, X3, lags=4)
                    rows.append(
                        {
                            "period": period,
                            "weight": weight,
                            "bps": bps,
                            "factor_set": factor_set,
                            "spec": "three_factor",
                            "score": score,
                            "alpha": res3["beta"][0],
                            "alpha_ann": res3["beta"][0] * 12.0,
                            "alpha_se": res3["se"][0],
                            "alpha_t": res3["t"][0],
                            "alpha_p_norm": res3["p_norm"][0],
                            "alpha_p_t": res3["p_t"][0],
                            "beta_mkt": res3["beta"][1],
                            "beta_smb": res3["beta"][2],
                            "se_smb": res3["se"][2],
                            "t_smb": res3["t"][2],
                            "beta_vmg": res3["beta"][3],
                            "se_vmg": res3["se"][3],
                            "t_vmg": res3["t"][3],
                            "r2": res3["r2"],
                        }
                    )
                    # Spec 2: zero-cost benchmark-adjusted (r_p - MKT) = a + b_smb SMB + b_vmg VMG
                    # Risk-free rate Rf cancels out identically in all three legs.
                    X2 = np.column_stack([np.ones(len(y)), smb, vmg])
                    res2 = hac_ols(y - mkt, X2, lags=4)
                    rows.append(
                        {
                            "period": period,
                            "weight": weight,
                            "bps": bps,
                            "factor_set": factor_set,
                            "spec": "active_over_mkt",
                            "score": score,
                            "alpha": res2["beta"][0],
                            "alpha_ann": res2["beta"][0] * 12.0,
                            "alpha_se": res2["se"][0],
                            "alpha_t": res2["t"][0],
                            "alpha_p_norm": res2["p_norm"][0],
                            "alpha_p_t": res2["p_t"][0],
                            "beta_mkt": 1.0,
                            "beta_smb": res2["beta"][1],
                            "se_smb": res2["se"][1],
                            "t_smb": res2["t"][1],
                            "beta_vmg": res2["beta"][2],
                            "se_vmg": res2["se"][2],
                            "t_vmg": res2["t"][2],
                            "r2": res2["r2"],
                        }
                    )
    return pd.DataFrame(rows)


def p2_style_analysis(v, period):
    """Style controls (raw, within, exclude_small, neutral) for primary EP, R3, RF3."""
    d0 = v.copy()
    d0["ln_mv"] = np.log(d0.total_mv)
    d0["bucket"] = quintiles(d0)
    cols = ["EP", "R3", "RF3"]
    path_rows = []
    for mode in ("raw", "within", "exclude_small", "neutral"):
        d = d0[d0.bucket != 0].copy() if mode == "exclude_small" else d0.copy()
        if mode == "neutral":
            d[cols] = pd.concat([residual(g, cols) for _, g in d.groupby("ym")])
        if mode == "within":
            ic = (
                pd.concat([rank_ic(g, cols) for _, g in d.groupby("bucket")])
                .groupby(level=0)
                .mean()
            )
            by = d.groupby(["ym", "bucket"])
            k = np.ceil(by.ym.transform("size") * 0.2)
            for c in cols:
                d[c] = k - by[c].rank(ascending=False, method="first")
        else:
            ic = rank_ic(d, cols)
        for c in cols:
            path = quota(d, c) if mode == "within" else replay(d, c)
            path_rows.append(
                path.assign(period=period, mode=mode, score=c, ic=ic[c]).reset_index()
            )
    paths = pd.concat(path_rows, ignore_index=True)

    summary_rows = []
    for (mode, score), g in paths.groupby(["mode", "score"]):
        r = g.set_index("ym")
        summary_rows.append(
            {
                "period": period,
                "mode": mode,
                "score": score,
                "ic": float(r.ic.mean()),
                "turnover": float(r.turnover.mean()),
                "net": float(r.nav.iloc[-1] ** (1.0 / 3.0) - 1.0),
                "drawdown": float((r.nav / r.nav.cummax().clip(lower=1.0) - 1.0).min()),
            }
        )
    pair_rows = []
    for mode in ("raw", "within", "exclude_small", "neutral"):
        sub = paths[paths["mode"] == mode]
        for left, right in [("RF3", "R3"), ("RF3", "EP"), ("R3", "EP")]:
            for metric in ("ic", "ret"):
                piv = sub.pivot(index="ym", columns="score", values=metric)
                diff = piv[left] - piv[right]
                yearly = diff.groupby(diff.index.str[:4]).mean().to_dict()
                pair_rows.append(
                    {
                        "period": period,
                        "mode": mode,
                        "left": left,
                        "right": right,
                        "metric": metric,
                        **paired(diff),
                        **{f"y{i}": v for i, (_, v) in enumerate(sorted(yearly.items()), 1)},
                    }
                )
    return pd.DataFrame(summary_rows), pd.DataFrame(pair_rows)


def size_weights_table(v, period):
    """Average Top-20% portfolio weight in each market-cap quintile (Q1 smallest .. Q5 largest)."""
    d = v.copy()
    d["bucket"] = quintiles(d)
    rows = []
    for score in FOCUS_MODELS:
        ew_shares, vw_shares = [], []
        for _, g in d.groupby("ym", sort=True):
            k = math.ceil(SELECT_FRAC * len(g))
            top = g.sort_values([score, "ts_code"], ascending=[False, True]).iloc[:k]
            ew_s = top.bucket.value_counts(normalize=True).reindex(range(5), fill_value=0.0)
            vw_s = (
                top.groupby("bucket").total_mv.sum() / top.total_mv.sum()
            ).reindex(range(5), fill_value=0.0)
            ew_shares.append(ew_s.to_numpy())
            vw_shares.append(vw_s.to_numpy())
        for wmode, arr in [("EW", np.mean(ew_shares, axis=0)), ("VW", np.mean(vw_shares, axis=0))]:
            rows.append(
                {
                    "period": period,
                    "score": score,
                    "weight": wmode,
                    **{f"mv_q{i + 1}": float(arr[i]) for i in range(5)},
                }
            )
    return pd.DataFrame(rows)


def rf3_mechanism_tables(v, period):
    """Open the P2 black box: 1D quintile and 2D tercile response curves of R3 vs RF3."""
    d = v.copy()
    # Mark Top-20% selections per month for R3 and RF3
    for m in ("R3", "RF3"):
        top_flags = np.zeros(len(d), dtype=float)
        for _, g in d.groupby("ym", sort=True):
            k = math.ceil(SELECT_FRAC * len(g))
            chosen_idx = g.sort_values([m, "ts_code"], ascending=[False, True]).index[:k]
            top_flags[chosen_idx] = 1.0
        d[f"sel_{m}"] = top_flags

    rows_1d = []
    for feat in ("z_ep", "z_roe", "z_mom"):
        x = d.groupby("ym")[feat].rank(method="first") - 1
        q = (5 * x // d.groupby("ym").ym.transform("size")).astype(int) + 1
        tmp = d.assign(q=q)
        # Monthly equal-weighted aggregation
        m_ret = tmp.dropna(subset=[Y]).groupby(["ym", "q"])[Y].mean().groupby("q").mean()
        m_r3 = tmp.groupby(["ym", "q"])["R3"].mean().groupby("q").mean()
        m_rf3 = tmp.groupby(["ym", "q"])["RF3"].mean().groupby("q").mean()
        # Share of each model's Top-20% holdings coming from quintile q
        sh_r3 = (
            tmp.groupby(["ym", "q"])["sel_R3"].sum()
            / tmp.groupby("ym")["sel_R3"].sum()
        ).groupby("q").mean()
        sh_rf3 = (
            tmp.groupby(["ym", "q"])["sel_RF3"].sum()
            / tmp.groupby("ym")["sel_RF3"].sum()
        ).groupby("q").mean()
        for qi in range(1, 6):
            rows_1d.append(
                {
                    "period": period,
                    "feature": feat,
                    "quintile": qi,
                    "realized_ret": float(m_ret.loc[qi]),
                    "r3_score": float(m_r3.loc[qi]),
                    "rf3_score": float(m_rf3.loc[qi]),
                    "r3_top20_share": float(sh_r3.loc[qi]),
                    "rf3_top20_share": float(sh_rf3.loc[qi]),
                }
            )

    rows_2d = []
    for f1, f2 in [("z_ep", "z_mom"), ("z_ep", "z_roe")]:
        x1 = d.groupby("ym")[f1].rank(method="first") - 1
        t1 = (3 * x1 // d.groupby("ym").ym.transform("size")).astype(int) + 1
        x2 = d.groupby("ym")[f2].rank(method="first") - 1
        t2 = (3 * x2 // d.groupby("ym").ym.transform("size")).astype(int) + 1
        tmp = d.assign(t1=t1, t2=t2)
        m_ret = tmp.dropna(subset=[Y]).groupby(["ym", "t1", "t2"])[Y].mean().groupby(["t1", "t2"]).mean()
        m_r3 = tmp.groupby(["ym", "t1", "t2"])["R3"].mean().groupby(["t1", "t2"]).mean()
        m_rf3 = tmp.groupby(["ym", "t1", "t2"])["RF3"].mean().groupby(["t1", "t2"]).mean()
        sh_r3 = (
            tmp.groupby(["ym", "t1", "t2"])["sel_R3"].sum()
            / tmp.groupby("ym")["sel_R3"].sum()
        ).groupby(["t1", "t2"]).mean()
        sh_rf3 = (
            tmp.groupby(["ym", "t1", "t2"])["sel_RF3"].sum()
            / tmp.groupby("ym")["sel_RF3"].sum()
        ).groupby(["t1", "t2"]).mean()
        for i in range(1, 4):
            for j in range(1, 4):
                rows_2d.append(
                    {
                        "period": period,
                        "pair": f"{f1}_x_{f2}",
                        "t1": i,
                        "t2": j,
                        "realized_ret": float(m_ret.loc[(i, j)]),
                        "r3_score": float(m_r3.loc[(i, j)]),
                        "rf3_score": float(m_rf3.loc[(i, j)]),
                        "r3_top20_share": float(sh_r3.loc[(i, j)]),
                        "rf3_top20_share": float(sh_rf3.loc[(i, j)]),
                        "share_diff": float(sh_rf3.loc[(i, j)] - sh_r3.loc[(i, j)]),
                    }
                )
    return pd.DataFrame(rows_1d), pd.DataFrame(rows_2d)


def r2_oos_table(full_panel, v, first_year, period):
    """Compute monthly-equal-weighted MSE and R2_oos relative to expanding HISTMEAN."""
    hist_means = {}
    for y in range(first_year, first_year + 3):
        tr, _, w = split(full_panel, y)
        hist_means[str(y)] = float(np.average(tr[Y].to_numpy(dtype=float), weights=w))
    obs = v.dropna(subset=[Y]).copy()
    obs["histmean"] = obs.ym.str[:4].map(hist_means)
    rows = []
    for c in R2_MODELS:
        mse_m = obs.groupby("ym").apply(
            lambda g: float(((g[Y] - g[c]) ** 2).mean()), include_groups=False
        )
        mse_h = obs.groupby("ym").apply(
            lambda g: float(((g[Y] - g["histmean"]) ** 2).mean()), include_groups=False
        )
        r2_all = 1.0 - float(mse_m.sum()) / float(mse_h.sum())
        row = {
            "period": period,
            "score": c,
            "months": len(mse_m),
            "mse_model": float(mse_m.mean()),
            "mse_histmean": float(mse_h.mean()),
            "r2_oos": r2_all,
        }
        for i, y in enumerate(range(first_year, first_year + 3), 1):
            ys = str(y)
            mm = mse_m[mse_m.index.str.startswith(ys)]
            mh = mse_h[mse_h.index.str.startswith(ys)]
            row[f"r2_y{i}"] = 1.0 - float(mm.sum()) / float(mh.sum())
        rows.append(row)
    return pd.DataFrame(rows)


def quintile_monotonicity_table(v, period):
    """Monthly score quintiles Q1 (lowest) .. Q5 (highest), Q5-Q1 spread, monotonicity."""
    obs = v.dropna(subset=[Y]).copy()
    pool_m = obs.groupby("ym")[Y].mean()
    rows = []
    for score in ["EP", "EQ3", "R3", "RF3", "R7", "RF7", "GB7"]:
        # Assign quintiles on FULL signal-date cross-section, then evaluate observed returns.
        x = v.groupby("ym")[score].rank(method="first") - 1
        q = (5 * x // v.groupby("ym").ym.transform("size")).astype(int) + 1
        tmp = v.assign(q=q).dropna(subset=[Y])
        piv = tmp.groupby(["ym", "q"])[Y].mean().unstack("q")
        means = piv.mean()
        spread = piv[5] - piv[1]
        excess = piv[5] - pool_m.reindex(piv.index)
        rho = float(spearmanr(np.arange(1, 6), [means[i] for i in range(1, 6)]).statistic)
        rows.append(
            {
                "period": period,
                "score": score,
                **{f"q{i}": float(means[i]) for i in range(1, 6)},
                "q5_minus_q1": float(spread.mean()),
                "q5_minus_pool": float(excess.mean()),
                "q5_gt_q1_months": int((spread > 0).sum()),
                "monotonicity_rho": rho,
            }
        )
    return pd.DataFrame(rows)


def ic_decay_table(v, period):
    """Non-overlapping forward single-month Rank IC decay at horizons h = 1, 2, 3, 6.

    Strictly uses only returns within the period [start_ym, end_ym] so dev never touches 2023+.
    """
    months = sorted(v.ym.unique())
    ret_mat = v.pivot(index="ym", columns="ts_code", values=Y).reindex(months)
    horizons = (1, 2, 3, 6)
    max_h = max(horizons)
    common_end_idx = len(months) - max_h  # inclusive index where h=6 still lies in period
    rows = []
    for h in horizons:
        valid_months = months[: len(months) - h + 1]
        target_months = months[h - 1 :]
        # Build paired frame for horizon h
        parts = []
        for sig_m, ret_m in zip(valid_months, target_months, strict=True):
            g = v[v.ym == sig_m][["ym", "ts_code", *FOCUS_MODELS]].copy()
            g[Y] = ret_mat.loc[ret_m].reindex(g.ts_code).to_numpy()
            parts.append(g)
        frame = pd.concat(parts, ignore_index=True)
        ic_df = rank_ic(frame, FOCUS_MODELS)
        ic_common = ic_df.loc[months[: common_end_idx + 1]]
        for c in FOCUS_MODELS:
            rows.append(
                {
                    "period": period,
                    "score": c,
                    "horizon": h,
                    "months_all": int(ic_df[c].notna().sum()),
                    "ic_all": float(ic_df[c].mean()),
                    "months_common": int(ic_common[c].notna().sum()),
                    "ic_common": float(ic_common[c].mean()),
                }
            )
    return pd.DataFrame(rows)


def stress_events_table(v, monthly, period):
    """Extract regime-stress snapshots: 2021 full year (dev) & 202311-202403 micro-cap shock (holdout)."""
    d = v.copy()
    d["bucket"] = quintiles(d)
    target_months = (
        [f"2021{m:02}" for m in range(1, 13)]
        if period == "development"
        else ["202311", "202312", "202401", "202402", "202403"]
    )
    ic_all = rank_ic(d, FOCUS_MODELS)
    rows = []
    for ym in target_months:
        g = d[d.ym == ym]
        k = math.ceil(SELECT_FRAC * len(g))
        for score in ["POOL", *FOCUS_MODELS]:
            if score == "POOL":
                q1_ew = float((g.bucket == 0).mean())
                ic_val = np.nan
            else:
                top = g.sort_values([score, "ts_code"], ascending=[False, True]).iloc[:k]
                q1_ew = float((top.bucket == 0).mean())
                ic_val = float(ic_all.loc[ym, score])
            ew_row = monthly[
                (monthly.ym == ym)
                & (monthly.score == score)
                & (monthly.weight == "EW")
                & (monthly.bps == PRIMARY_BPS)
                & (monthly.assumption == "median")
            ].iloc[0]
            vw_row = monthly[
                (monthly.ym == ym)
                & (monthly.score == score)
                & (monthly.weight == "VW")
                & (monthly.bps == PRIMARY_BPS)
                & (monthly.assumption == "median")
            ].iloc[0]
            rows.append(
                {
                    "period": period,
                    "ym": ym,
                    "score": score,
                    "ic": ic_val,
                    "ew_net_ret": float(ew_row.ret),
                    "vw_net_ret": float(vw_row.ret),
                    "mv_q1_share": q1_ew,
                }
            )
    return pd.DataFrame(rows)


def run_period(run_root, first_year, period, ref_dir):
    """Run all D1-D4 diagnostics for one frozen period without modifying frozen artifacts."""
    raw = pd.read_parquet(run_root / "panel.parquet")
    p = standardize(raw, False)
    v = p[p.ym >= f"{first_year}01"].reset_index(drop=True)
    scores = pd.read_parquet(run_root / "core.parquet")
    pd.testing.assert_frame_equal(v[KEY], scores[KEY])
    cols = scores.columns.difference(KEY).tolist()
    v[cols] = scores[cols]

    # D1: EW and VW paths (all cost grid + stress assumptions for summary/costs)
    monthly_parts = []
    cost_rows = []
    for weight in ("EW", "VW"):
        # Compute benchmark POOL first at each (bps, assumption)
        bench_cache = {}
        for bps in COST_GRID:
            for assumption in STRESS:
                bpath = simulate_weighted(v, "POOL", weight, bps, assumption)
                bench_cache[(bps, assumption)] = bpath
                if assumption == "median" and bps in (0, PRIMARY_BPS):
                    monthly_parts.append(bpath)
                cost_rows.append(
                    {
                        "period": period,
                        "score": "POOL",
                        "weight": weight,
                        "bps": bps,
                        "assumption": assumption,
                        **summarize_path(bpath, None),
                    }
                )
        for score in MODELS:
            for bps in COST_GRID:
                for assumption in STRESS:
                    path = simulate_weighted(v, score, weight, bps, assumption)
                    if assumption == "median" and bps in (0, PRIMARY_BPS):
                        monthly_parts.append(path)
                    b_ret = bench_cache[(bps, assumption)].ret.to_numpy()
                    cost_rows.append(
                        {
                            "period": period,
                            "score": score,
                            "weight": weight,
                            "bps": bps,
                            "assumption": assumption,
                            **summarize_path(path, b_ret),
                        }
                    )
    monthly = pd.concat(monthly_parts, ignore_index=True)
    costs = pd.DataFrame(cost_rows)

    # Reconcile EW 10bp median paths against frozen 015 core_monthly.csv to 1e-12
    ref = pd.read_csv(ref_dir / "core_monthly.csv", dtype={"ym": str})
    ref_std = ref[ref["mode"] == "standard"]
    for score in ["POOL", *MODELS]:
        mine = monthly[
            (monthly.score == score)
            & (monthly.weight == "EW")
            & (monthly.bps == PRIMARY_BPS)
            & (monthly.assumption == "median")
        ].set_index("ym")
        orig = ref_std[ref_std.score == score].set_index("ym")
        np.testing.assert_allclose(mine.ret, orig.ret, atol=1e-10, rtol=0)
        np.testing.assert_allclose(mine.nav, orig.nav, atol=1e-10, rtol=0)
        np.testing.assert_allclose(mine.turnover, orig.turnover, atol=1e-10, rtol=0)

    ic = rank_ic(v, MODELS).mean()
    summary = costs[(costs.assumption == "median") & (costs.bps.isin([0, PRIMARY_BPS]))].copy()
    summary["ic"] = summary.score.map(ic)

    # D2: In-panel 3-factor Alpha regressions
    factors = build_panel_factors(v)
    factors.insert(0, "period", period)
    alphas = run_factor_regressions(monthly, factors, period)

    # D3: P2 style controls + MV distribution + RF3 1D/2D mechanism
    p2_style, p2_pairs = p2_style_analysis(v, period)
    # Reconcile EP neutral/within/exclude_small/raw against frozen 015 style_summary.csv
    ref_style = pd.read_csv(ref_dir / "style_summary.csv").set_index(["mode", "score"])
    for mode in ("raw", "within", "exclude_small", "neutral"):
        ep_row = p2_style[(p2_style["mode"] == mode) & (p2_style.score == "EP")].iloc[0]
        np.testing.assert_allclose(ep_row["net"], ref_style.loc[(mode, "EP"), "net"], atol=1e-10)
        np.testing.assert_allclose(ep_row["ic"], ref_style.loc[(mode, "EP"), "ic"], atol=1e-10)

    mv_weights = size_weights_table(v, period)
    mech_1d, mech_2d = rf3_mechanism_tables(v, period)

    # D4: R2_oos, Q1-Q5 monotonicity, IC decay, stress events
    r2_df = r2_oos_table(p, v, first_year, period)
    q_df = quintile_monotonicity_table(v, period)
    decay_df = ic_decay_table(v, period)
    stress_df = stress_events_table(v, monthly, period)

    return {
        "weighting_summary": summary,
        "weighting_costs": costs,
        "weighting_monthly": monthly[monthly.bps == PRIMARY_BPS].assign(period=period),
        "factors_monthly": factors,
        "alpha_regression": alphas,
        "p2_style_summary": p2_style,
        "p2_style_pairs": p2_pairs,
        "size_weights": mv_weights,
        "mechanism_1d": mech_1d,
        "mechanism_2d": mech_2d,
        "r2_oos": r2_df,
        "quintiles": q_df,
        "ic_decay": decay_df,
        "stress_events": stress_df,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-run", type=Path, default=Path(".private/fwd-dev01"))
    ap.add_argument("--holdout-run", type=Path, default=Path(".private/fwd-hold01"))
    ap.add_argument("--out", type=Path, default=Path("output/report/forward/diagnostics"))
    args = ap.parse_args()

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    dev_res = run_period(args.dev_run, 2020, "development", Path("output/report/forward/development"))
    ho_res = run_period(args.holdout_run, 2023, "holdout", Path("output/report/forward/holdout"))

    for name in dev_res:
        combined = pd.concat([dev_res[name], ho_res[name]], ignore_index=True)
        combined.to_csv(out / f"{name}.csv", index=False, float_format="%.12g")
    print(f"Wrote {len(dev_res)} diagnostic tables to {out}")


if __name__ == "__main__":
    main()
