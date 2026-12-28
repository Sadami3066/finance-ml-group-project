"""Fixed parameters, expanding annual fits. Generate scores before measuring performance."""

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from Code.forward_fit import FORESTS, KEY, RIDGES, X, Y, choose
from tools.forward.data import SEVEN, F, L, standardize
from tools.models.fit import BASE
from tools.study.cross import predict

FIXED = {
    "RIDGE3": "ridge_0.001",
    "RF3": "rf_5_500",
    "GB": "GB_7_500",
    "LAMBDA": "LAMBDA_31_100",
}
CORE = {
    "R1": ("RIDGE3", X[:1]),
    "R3": ("RIDGE3", X),
    "RF3": ("RF3", X),
    "R7": ("RIDGE3", SEVEN),
    "RF7": ("RF3", SEVEN),
    "GB7": ("GB", SEVEN),
    "LM7": ("LAMBDA", SEVEN),
}
EXTRA = {
    prefix + key: (model, SEVEN + cols)
    for prefix, model in [("R", "RIDGE3"), ("GB", "GB")]
    for key, cols in [("7", []), ("9F", F), ("9L", L), ("11", F + L)]
}


def split(p, year):
    test = p[p.ym.str.startswith(str(year))]
    at = test.t_signal.min()
    train = p[(p.t_exit < at) & (p.t_signal < at) & p[Y].notna()]
    if (
        year not in range(2020, 2026)
        or test.ym.nunique() != 12
        or train.ym.nunique() < 36
    ):
        raise ValueError("Bad fold")
    w = 1 / (train.ym.nunique() * train.groupby("ym").ym.transform("size"))
    np.testing.assert_allclose(w.sum(), 1)
    return train, test, w


def fit(raw, out, first, extra=False):
    if first not in (2020, 2023):
        raise ValueError("Invalid horizon")
    p = standardize(raw.dropna(subset=F + L) if extra else raw, extra)
    old = pd.read_csv("output/report/models/folds.csv").set_index(["year", "model"])
    hist = pd.read_csv(BASE / "refit/base/inner.csv", index_col=0).loc[202001:202211]
    if len(hist) != 35 or (choose(hist, RIDGES), choose(hist, FORESTS)) != (
        FIXED["RIDGE3"],
        FIXED["RF3"],
    ):
        raise ValueError("Setting mismatch")

    def one(y):
        tr, v, w = split(p, y)
        if y == 2023 and tr.ym.max() != "202211":
            raise ValueError("Exit boundary")
        scores = v[KEY].copy()
        scores["EP"] = v.z_ep
        scores["EQ3"] = v[X].mean(axis=1)
        for name, (m, cols) in (EXTRA if extra else CORE).items():
            setting = FIXED[m] if first == 2023 else old.loc[(y, m), "setting"]
            scores[name] = predict(tr, v, w, cols, m, setting)
            print(y, name, setting, flush=True)
        if not np.isfinite(scores.drop(columns=KEY)).all(axis=None):
            raise ValueError("Nonfinite forecast")
        return scores, {
            "year": y,
            "rows": len(tr),
            "last_exit": tr.t_exit.max(),
            "asof": v.t_signal.min(),
            "scored": len(v),
        }

    with ThreadPoolExecutor(3) as pool:
        parts = list(pool.map(one, range(first, first + 3)))
    label = "extra" if extra else "core"
    pd.concat([z[0] for z in parts], ignore_index=True).to_parquet(
        out / f"{label}.parquet"
    )
    pd.DataFrame([z[1] for z in parts]).to_csv(
        out / "public" / f"{label}_folds.csv", index=False
    )
