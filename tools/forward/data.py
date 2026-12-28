"""Build only the requested period. Join reports strictly after announcement."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_fit import KEY, Y
from Code.panel import asof_roe, momentum
from Code.sources import PANEL, PANEL_SHA, digest, read_checked
from tools.models.fit import BASE, panel
from tools.study.cross import SETS

MARKET = Path("data/raw/market")
HASHES = {
    "daily": "2cb5bdafc18f7c690e1fdb1bcfcf4d342a6dbc73d5c42df64dd21e2ad5f4a363",
    "valuation": "e94d2590d8d408d99b20cac2add32422325bd459cf553e192a9ba12bbc7c9e63",
}
F = ["growth", "cash_equity"]
L = ["turn20", "amount20"]
SEVEN = SETS["SP"]
RAW = [
    "ep_neutral_z",
    "roe",
    "mom_open",
    "size",
    "float_share",
    "reversal",
    "volatility",
]
NAMES = SEVEN + F + L


def reports(end):
    rows = []
    for year in range(2014, int(end[:4])):
        root = Path("data/raw/extension/roe")
        page = 1
        while True:
            r = json.loads(read_checked(root / f"{year}-{page:02}.json"))["result"]
            rows.extend(r["data"])
            if page == r["pages"]:
                break
            page += 1
    a = pd.DataFrame(rows).rename(
        columns={
            "SECUCODE": "ts_code",
            "REPORTDATE": "fiscal",
            "NOTICE_DATE": "published",
            "UPDATE_DATE": "updated",
        }
    )
    a = a[a.ts_code.str.endswith((".SH", ".SZ"))].copy()
    for c in ("fiscal", "published", "updated"):
        a[c] = pd.to_datetime(a[c])
    if a.duplicated(["ts_code", "fiscal"]).any() or (a.published <= a.fiscal).any():
        raise ValueError("Bad report key/date")
    a["roe"] = a.WEIGHTAVG_ROE / 100
    a["growth"] = a.YSTZ / 100
    a["cash_equity"] = a.MGJYXJJE / a.BPS.where(a.BPS > 0)
    return a


def standardize(p, extended):
    p = p.copy()
    for raw, col in zip(
        RAW + (F + L if extended else []), NAMES[: 11 if extended else 7], strict=True
    ):
        x = p[raw]
        if col != "z_ep":
            g = x.groupby(p.ym)
            x = x.clip(g.transform("quantile", q=0.01), g.transform("quantile", q=0.99))
        g = x.groupby(p.ym)
        p[col] = (x - g.transform("mean")) / g.transform("std", ddof=0)
        if not np.isfinite(p[col]).all():
            raise ValueError(col)
    return p


def history(d, p):
    r = d.pivot(index="ym", columns="ts_code", values=Y)
    dates = d.groupby("ym").t_exit.max().shift(2)
    i, j = r.index.get_indexer(p.ym), r.columns.get_indexer(p.ts_code)
    if (i < 12).any() or (j < 0).any() or not (p.ym.map(dates) < p.t_signal).all():
        raise ValueError("history")
    past = r.to_numpy()[i[:, None] - np.arange(2, 13), j[:, None]]
    np.testing.assert_allclose(
        (1 + past).prod(axis=1) - 1, p.mom_open, atol=1e-12, rtol=0
    )
    return -past[:, 0], past.std(axis=1, ddof=1)


def build(end):
    if end not in ("202212", "202512") or digest(read_checked(PANEL)) != PANEL_SHA:
        raise ValueError("snapshot")
    d = pd.read_parquet(PANEL, filters=[("ym", "<=", end)])
    d = (
        d[d.ts_code.str.endswith((".SH", ".SZ"))]
        .sort_values(KEY)
        .reset_index(drop=True)
    )
    dates = ["t_signal", "t_enter", "t_exit"]
    for c in dates:
        d[c] = pd.to_datetime(d[c], format="%Y%m%d")
    cal = d[["ym", *dates]].drop_duplicates()
    if (
        d.duplicated(KEY).any()
        or cal.ym.tolist()
        != pd.period_range("2015-01", end, freq="M").strftime("%Y%m").tolist()
        or not (d.t_signal.dt.strftime("%Y%m") == d.ym).all()
        or not ((d.t_signal < d.t_enter) & (d.t_enter < d.t_exit)).all()
        or not np.array_equal(cal.t_enter.values[1:], cal.t_exit.values[:-1])
        or not (d[Y].dropna() > -1).all()
    ):
        raise ValueError("calendar")
    a = reports(end)
    old = panel(BASE)
    fields = (
        KEY
        + dates
        + [
            "ep_neutral_z",
            "total_mv",
            "circ_mv",
            "l1_code",
            "roe",
            "published",
            "updated",
            "fiscal",
            "ORG_CODE",
            "mom_open",
            Y,
        ]
    )
    p = old[fields].copy()
    if end == "202512":
        d["mom_open"] = momentum(d)
        t = asof_roe(d[d.ym > "202212"], a)
        t = t.dropna(subset=["roe", "mom_open", "ep_neutral_z"])
        if (t.t_signal <= t.published).any() or (
            t.t_signal - t.published
        ).dt.days.max() > 550:
            raise ValueError("report date")
        if t.groupby("ts_code").ORG_CODE.nunique().max() > 1:
            raise ValueError("issuer change")
        p = pd.concat([p, t[fields]], ignore_index=True)
    p["size"] = np.log(p.total_mv)
    p["float_share"] = p.circ_mv / p.total_mv
    p["reversal"], p["volatility"] = history(d, p)
    keys = ["ts_code", "fiscal", "published", "ORG_CODE"]
    p = p.merge(
        a[keys + F + ["updated"]].rename(columns={"updated": "extra_updated"}),
        on=keys,
        how="left",
        validate="m:1",
    )
    # Known corrected disclosures lack independently reconstructed extra fields.
    p.loc[p.ts_code.eq("002871.SZ") & p.fiscal.dt.year.isin([2019, 2020]), F] = np.nan
    return p, cal


def liquidity(p, cal):
    import hashlib

    import duckdb

    for name, expected in HASHES.items():
        with (MARKET / f"{name}.parquet").open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError("Market snapshot")
    db = duckdb.connect(config={"threads": 3, "memory_limit": "1200MB"})
    last = pd.Timestamp(cal.t_signal.max()).strftime("%Y-%m-%d")
    dates = db.execute(f"""select distinct cast(date as date) as day from 'data/raw/market/daily.parquet'
        where cast(date as date) between '2015-11-01' and '{last}' order by day""").df()
    days = pd.DatetimeIndex(dates.day)
    windows = []
    for row in cal[cal.ym >= "201601"].itertuples():
        i = days.get_loc(row.t_signal)
        if i < 19:
            raise ValueError("Calendar")
        windows.append(pd.DataFrame({"ym": row.ym, "day": days[i - 19 : i + 1]}))
    import pyarrow as pa

    db.register(
        "windows", pa.Table.from_pandas(pd.concat(windows), preserve_index=False)
    )
    for name, field in [("daily", "amount"), ("valuation", "turn")]:
        db.execute(f"""create table {name} as select cast(stock_code as varchar) as code,
        cast(date as date) as day,{field} from 'data/raw/market/{name}.parquet'
        where cast(date as date) between '2015-11-01' and '{last}' and {field}>0 and isfinite({field})""")
    for y in range(2015, int(last[:4]) + 1):
        for name in HASHES:
            if db.execute(
                f"select count(*)-count(distinct (code,day)) from {name} where year(day)={y}"
            ).fetchone()[0]:
                raise ValueError("Duplicated quote")
    # Annual slices bound the hash join memory.
    chunks = []
    for y in range(2016, int(last[:4]) + 1):
        chunks.append(
            db.execute(f"""
        with d as (select * from daily where year(day) between {y - 1} and {y}),
             v as (select * from valuation where year(day) between {y - 1} and {y})
        select ym,code,count(*) as valid_days,avg(turn) as turn20,ln(avg(amount)) as amount20
        from (select * from windows where left(ym,4)='{y}') w join d using(day) join v using(day,code)
        group by ym,code""").df()
        )
    db.close()
    a = pd.concat(chunks)
    if a.valid_days.max() > 20:
        raise ValueError("Liquidity window")
    a.loc[a.valid_days < 15, L] = np.nan
    z = p.assign(code=p.ts_code.str[:6]).merge(
        a, on=["ym", "code"], how="left", validate="1:1"
    )
    if z[L].notna().all(axis=1).mean() < 0.8:
        raise ValueError("Low liquidity coverage")
    return z
