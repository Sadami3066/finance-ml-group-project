"""Development panel: all filtering uses information available on the signal date."""

import numpy as np
import pandas as pd

from .sources import PANEL, PANEL_SHA, YEARS, annual, digest, read_checked

FEATURES = ["ep_neutral_z", "roe", "mom_open"]
KEY = ["ym", "ts_code"]
Y = "ret_open_1m"


def base():
    if digest(read_checked(PANEL)) != PANEL_SHA:
        raise ValueError("Unknown course panel")
    d = pd.read_parquet(PANEL, filters=[("ym", "<=", "202212")])
    if d.duplicated(KEY).any() or d[KEY].isna().any().any():
        raise ValueError("Invalid stock-month keys")
    dates = ["t_signal", "t_enter", "t_exit"]
    for c in dates:
        d[c] = pd.to_datetime(d[c], format="%Y%m%d")
    cal = d[["ym"] + dates].drop_duplicates().sort_values("ym")
    expected = pd.period_range("2015-01", "2022-12", freq="M").strftime("%Y%m").tolist()
    if (
        cal.ym.tolist() != expected
        or not cal.t_signal.dt.strftime("%Y%m").eq(cal.ym).all()
        or not ((cal.t_signal < cal.t_enter) & (cal.t_enter < cal.t_exit)).all()
        or not np.array_equal(cal.t_enter.values[1:], cal.t_exit.values[:-1])
    ):
        raise ValueError("Broken trading calendar")
    if not (
        d.split.eq("validation").eq(d.ym >= "202001").all()
        and set(d.split) == {"research", "validation"}
    ):
        raise ValueError("Invalid time split")
    d = (
        d.loc[d.ts_code.str.endswith((".SH", ".SZ"))]
        .sort_values(KEY)
        .reset_index(drop=True)
    )
    if not (
        (d.total_mv > 0).all()
        and d.l1_code.notna().all()
        and np.isfinite(d.ep_neutral_z).all()
        and (d[Y].dropna() > -1).all()
        and np.isfinite(d[Y].dropna()).all()
    ):
        raise ValueError("Invalid course panel fields")
    return d


def financials():
    a = pd.DataFrame([r for year in YEARS for r in annual(year)])
    a = a[a.SECUCODE.str.endswith((".SH", ".SZ"))].rename(
        columns={
            "SECUCODE": "ts_code",
            "REPORTDATE": "fiscal",
            "NOTICE_DATE": "published",
            "UPDATE_DATE": "updated",
            "WEIGHTAVG_ROE": "roe",
        }
    )
    for c in ["published", "updated", "fiscal"]:
        a[c] = pd.to_datetime(a[c])
    a["roe"] = pd.to_numeric(a.roe) / 100
    if a.duplicated(["ts_code", "fiscal"]).any() or (a.published <= a.fiscal).any():
        raise ValueError("Invalid annual dates")
    return a


def asof_roe(d, a):
    # Never let a later publication of an older fiscal year displace a newer year.
    a = a.dropna(subset=["published"]).sort_values(["published", "fiscal"])
    a = a[a.groupby("ts_code").fiscal.cummax().eq(a.fiscal)]
    cols = ["ts_code", "published", "fiscal", "updated", "roe", "ORG_CODE"]
    out = pd.merge_asof(
        d.sort_values("t_signal"),
        a[cols],
        by="ts_code",
        left_on="t_signal",
        right_on="published",
        allow_exact_matches=False,
    )
    age = (out.t_signal - out.published).dt.days
    out.loc[~age.between(1, 550), "roe"] = np.nan
    out["revision_risk"] = out.updated.isna() | out.updated.ge(out.t_signal)
    return out.sort_values(KEY).reset_index(drop=True)


def momentum(d):
    # Matrix rows = consecutive calendar signal months, never next non-missing row.
    r = d.pivot(index="ym", columns="ts_code", values=Y)
    r.index = pd.to_datetime(r.index, format="%Y%m").to_period("M")
    r = r.reindex(pd.period_range(r.index.min(), r.index.max(), freq="M"))
    mom = np.expm1(np.log1p(r).shift(2).rolling(11, min_periods=11).sum())
    mom.index = mom.index.strftime("%Y%m")
    return mom.to_numpy()[
        mom.index.get_indexer(d.ym), mom.columns.get_indexer(d.ts_code)
    ]


def prepare():
    d = base()
    a = financials()
    # The ticker is a proxy identifier. Quarantine observed multi-issuer codes.
    conflict = a.groupby("ts_code").ORG_CODE.nunique().loc[lambda s: s > 1].index
    d = asof_roe(d, a[~a.ts_code.isin(conflict)])
    d["mom_open"] = momentum(d)
    d["common"] = np.isfinite(d[FEATURES]).all(axis=1)
    d["has_y"] = d[Y].notna()
    audit = (
        d.assign(
            roe_ok=d.roe.notna(),
            mom_ok=d.mom_open.notna(),
            paired=d.common & d.has_y,
            revised=d.common & d.revision_risk,
            id_conflict=d.ts_code.isin(conflict),
        )
        .groupby("ym")
        .agg(
            course=("ts_code", "size"),
            valid_returns=("has_y", "sum"),
            roe=("roe_ok", "sum"),
            mom=("mom_ok", "sum"),
            common=("common", "sum"),
            paired=("paired", "sum"),
            update_not_prior=("revised", "sum"),
            conflicting_ids=("id_conflict", "sum"),
        )
    )
    if audit.loc["201601":].common.min() < 100:
        raise ValueError("Insufficient monthly coverage")
    # EP is already winsorized and neutralized by the instructor. Re-scale only.
    p = d[d.common].copy()
    x = p[FEATURES].copy()
    for c in FEATURES[1:]:
        g = p.groupby("ym")[c]
        x[c] = p[c].clip(
            g.transform("quantile", q=0.01), g.transform("quantile", q=0.99)
        )
    g = x.groupby(p.ym)
    p[["z_ep", "z_roe", "z_mom"]] = (x - g.transform("mean")) / g.transform(
        "std", ddof=0
    )
    if not np.isfinite(p[["z_ep", "z_roe", "z_mom"]]).all().all():
        raise ValueError("Invalid standardization")
    return d, p.reset_index(drop=True), audit
