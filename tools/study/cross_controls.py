"""Post-hoc control for industry and log market cap on both sides of each pair."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_eval import paired, replay
from Code.forward_fit import KEY, rank_ic
from tools.models.fit import BASE, panel
from tools.study.cross import MODELS


def residual(g, cols):
    design = pd.get_dummies(g.l1_code, dtype=float)
    design["size"] = g.ln_mv - g.ln_mv.mean()
    x = design.to_numpy()
    r = g[cols] - x @ np.linalg.lstsq(x, g[cols], rcond=None)[0]
    np.testing.assert_allclose(x.T @ r, 0, atol=1e-7)
    return r / r.std(ddof=0)


def run(root):
    p = panel(BASE)
    v = p[p.ym >= "202001"].reset_index(drop=True)
    pred = pd.concat(
        [pd.read_parquet(root / f"{y}.parquet") for y in range(2020, 2023)],
        ignore_index=True,
    )
    pd.testing.assert_frame_equal(v[KEY], pred[KEY])
    cols = [f"{m}_{k}" for m in MODELS for k in ("B", "SP")]
    v[cols] = pred[cols]
    v["EP"] = v.z_ep
    cols.append("EP")
    paths, rows = [], []
    for variant in ["raw", "neutral"]:
        if variant == "neutral":
            v[cols] = pd.concat([residual(g, cols) for _, g in v.groupby("ym")])
        ic = rank_ic(v, cols)
        old = pd.read_csv(
            f"output/report/study/{variant}.csv", dtype={"ym": str}
        ).query("policy=='standard'")
        books = {}
        for c in cols:
            book = replay(v, c)
            book["ic"] = ic[c]
            if not c.endswith("_SP"):
                ref = old[old.score == c.removesuffix("_B")].set_index("ym")
                np.testing.assert_allclose(
                    book[["ic", "ret"]], ref[["ic", "net"]], rtol=0, atol=1e-10
                )
            paths.append(book.assign(score=c, variant=variant).reset_index())
            books[c] = book
        for m in MODELS:
            a = books[m + "_SP"]
            for b in [m + "_B", "EP"]:
                for field in ["ic", "ret"]:
                    delta = a[field] - books[b][field]
                    rows.append(
                        dict(
                            variant=variant,
                            model=m,
                            reference=b,
                            metric=field,
                            before2022=delta.loc[:"202112"].mean(),
                            **paired(delta),
                        )
                    )
    for name, df in [
        ("controls", pd.concat(paths)),
        ("sensitivity", pd.DataFrame(rows)),
    ]:
        df.to_csv(
            root / "public" / f"{name}.csv", index=False, float_format="%.12g", mode="x"
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
