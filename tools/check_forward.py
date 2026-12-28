"""Independent post-score checks. Export counts only, never stock identifiers."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from Code.forward_fit import KEY, Y
from tools.forward.data import F, L
from tools.forward.score import split


def audit(root, dest):
    import duckdb

    p = pd.read_parquet(root / "panel.parquet")
    first = int(p.ym.max()[:4]) - 2
    out = root / "public"
    if p.duplicated(KEY).any() or not (p.published < p.t_signal).all():
        raise ValueError("keys/report date")
    for name, raw in [("core", p), ("extra", p.dropna(subset=F + L))]:
        for year in range(first, first + 3):
            train, test, w = split(raw, year)
            assert train.t_exit.max() < test.t_signal.min()
            np.testing.assert_allclose(
                w.groupby(train.ym).sum(), 1 / train.ym.nunique()
            )
        pred = pd.read_parquet(root / f"{name}.parquet")
        v = raw[raw.ym >= str(first) + "01"].reset_index(drop=True)
        pd.testing.assert_frame_equal(v[KEY], pred[KEY])
        scores = pred.columns.difference(KEY)
        v[scores] = pred[scores]
        summary = pd.read_csv(out / f"{name}_monthly.csv", dtype={"ym": str})
        ref = summary[summary["mode"] != "buffer"].pivot(
            index="ym", columns="score", values="ic"
        )
        for ym, g in v.dropna(subset=[Y]).groupby("ym"):
            for c in scores:
                np.testing.assert_allclose(
                    spearmanr(g[c], g[Y]).statistic, ref.at[ym, c], rtol=0, atol=1e-10
                )
        if name == "core":
            core = v
    v = core
    # Presence of a daily print is necessary but does not ensure a fill at the open.
    con = duckdb.connect(config={"threads": 2, "memory_limit": "1200MB"})
    con.register(
        "dates",
        pd.DataFrame({"day": pd.DatetimeIndex(sorted(set(v.t_enter) | set(v.t_exit)))}),
    )
    quote = con.execute("""select stock_code, day from 'data/raw/market/daily.parquet'
                         join dates on "date"=day where open>0 and amount>0""").df()
    con.close()
    quoted = pd.MultiIndex.from_frame(quote)
    keys = pd.MultiIndex.from_frame
    book = pd.read_parquet(root / "targets.parquet").merge(
        v[KEY + [Y, "t_enter", "t_exit"]], on=KEY, validate="m:1"
    )
    book["stock_code"] = book.ts_code.str[:6]
    book["no_entry"] = ~keys(book[["stock_code", "t_enter"]]).isin(quoted)
    book["no_exit"] = ~keys(book[["stock_code", "t_exit"]]).isin(quoted)
    book["unknown"] = book[Y].isna()
    report = book.groupby(["score", "policy"]).agg(
        seats=("ym", "size"),
        missing_labels=("unknown", "sum"),
        no_entry_print=("no_entry", "sum"),
        no_exit_print=("no_exit", "sum"),
    )
    dest.mkdir(parents=True, exist_ok=False)
    report.to_csv(dest / "execution_audit.csv")
    print(
        first,
        "rank correlations checked for 19 scores x 36 months; quote coverage checked",
    )


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]))
