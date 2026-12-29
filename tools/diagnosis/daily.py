"""Expand the execution sample with previously archived opens only."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.diagnosis.common import load
from tools.models.evaluate import dump
from tools.study.daily import block_difference, execution


def archived(root):
    meta = json.loads((root / "manifest.json").read_text(encoding="utf-8"))

    def read(k):
        path = root / (k + ".csv")
        if hashlib.sha256(path.read_bytes()).hexdigest() != meta[k]["sha256"]:
            raise ValueError("Quote changed")
        return pd.read_csv(path)

    return meta, read


def prices(read, key, cal):
    d = read(key)
    assert d.adjustflag.eq(1).all() and d.code.eq(key.removeprefix("1_")).all()
    d.index = pd.to_datetime(d.date)
    assert d.index.is_unique and d.index.max() <= pd.Timestamp("20230201")
    return d.open.where((d.tradestatus == 1) & (d.volume > 0) & (d.open > 0)).reindex(
        cal
    )


def main():
    dest, _, v = load()
    r = Path(".private/study/daily")
    b = Path(".private/provenance/quotes")
    meta, read = archived(r)
    _, other = archived(b)
    c = read("calendar")
    cal = pd.DatetimeIndex(c.calendar_date[c.is_trading_day == 1])
    cal = cal[cal >= pd.Timestamp("20200101")]
    assert (
        cal.is_unique
        and cal.is_monotonic_increasing
        and cal[-1] == pd.Timestamp("20230201")
    )
    known = {k: prices(read, k, cal) for k in meta if k.startswith(("sh.", "sz."))}
    extra = {
        k: prices(other, "1_" + k, cal)
        for k in (b / "sample.txt").read_text(encoding="utf-8").splitlines()
    }
    common = known.keys() & extra.keys()
    assert len(known) == 45 and len(extra) == 30
    for code in common:
        np.testing.assert_allclose(
            known[code], extra[code], rtol=0, atol=1e-8, equal_nan=True
        )
    print("overlap", len(common))
    rows = []
    for cohort, prices_by_name in [("original", known), ("expanded", known | extra)]:
        opens = pd.DataFrame(
            {k[3:] + "." + k[:2].upper(): a for k, a in prices_by_name.items()}
        )
        d = v[v.ts_code.isin(opens.columns)].assign(
            date=lambda t: t.t_signal, score=lambda t: t.RIDGE3
        )
        d = d.sort_values(["date", "score", "ts_code"], ascending=[True, False, True])
        out = execution(d, opens)
        assert len(out) == 36
        out["pool"] = out.ym.map(d.groupby("ym").size())
        rows.append(out.assign(cohort=cohort, source_count=len(prices_by_name)))
        print(
            cohort,
            len(prices_by_name),
            d.ts_code.nunique(),
            len(d),
            out.common.sum(),
            out.targets.sum(),
            block_difference(out.set_index("ym").eval("staged-single")),
        )
    dump(pd.concat(rows), dest, "staged")


if __name__ == "__main__":
    main()
