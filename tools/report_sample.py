"""Extract only counts from the local corrected development panel and original coverage."""

import sys
from pathlib import Path

import pandas as pd

from Code.forward_fit import KEY, Y
from tools.models.fit import BASE, panel


def main(dest):
    d = panel(BASE)
    if d.duplicated(KEY).any() or d.ym.max() != "202212":
        raise ValueError("Unexpected keys")
    audit = pd.read_csv("runs/baseline/coverage.csv", dtype={"ym": str}).query(
        "ym >= '202001'"
    )
    d = d[d.ym >= "202001"]
    ref = audit.set_index("ym")
    if (
        len(ref) != 36
        or not d.groupby("ym").size().equals(ref.common)
        or not d.groupby("ym")[Y].count().equals(ref.paired)
    ):
        raise ValueError("Coverage differs from original")
    rows = []
    for y in ["2020", "2021", "2022", "all"]:
        a = audit if y == "all" else audit[audit.ym.str.startswith(y)]
        q = d if y == "all" else d[d.ym.str.startswith(y)]
        rows.append(
            dict(
                year=y,
                **a[["course", "roe", "mom", "common", "paired"]].sum(),
                missing=q[Y].isna().sum(),
                codes=q.ts_code.nunique(),
            )
        )
    pd.DataFrame(rows).to_csv(dest, mode="x", index=False)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
