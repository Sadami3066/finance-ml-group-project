"""Second implementation of the three annual fits on the corrected snapshot."""

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from threadpoolctl import threadpool_limits

from Code.forward_fit import KEY, RIDGES, X, Y
from tools.diagnosis.common import B, load
from tools.models.evaluate import dump


def ridge_predict(x, y, w, xt, penalty):
    design = np.column_stack([np.ones(len(y)), x])
    gram = design.T @ (design * w[:, None])
    gram[1:, 1:] += penalty * np.eye(x.shape[1])
    beta = np.linalg.solve(gram, design.T @ (w * y))
    return beta[0] + xt @ beta[1:]


def main():
    dest, p, v = load()
    scores = pd.read_parquet(B / "scores.parquet")
    grid = pd.read_parquet(B / "grid.parquet").set_index(KEY)
    assert scores[KEY].equals(v[KEY])
    np.testing.assert_allclose(v.z_ep, scores.EP)
    np.testing.assert_allclose(v[X].sum(axis=1) / 3, scores.EQ3)

    def fit(year):
        test = v.ym.str.startswith(str(year))
        at = v.loc[test, "t_signal"].min()
        train = p[(p.t_signal < at) & (p.t_exit < at) & p[Y].notna()]
        counts = train.ym.value_counts()
        w = (1 / counts[train.ym].to_numpy()) / len(counts)
        np.testing.assert_allclose(sum(w), 1)
        x = train[X].to_numpy()
        y = train[Y].to_numpy()
        xt = v.loc[test, X].to_numpy()
        history = p.loc[(p.ym >= "201801") & (p.t_exit < at)].set_index(KEY)
        g = grid.loc[history.index].assign(label=history[Y]).dropna(subset=["label"])
        mean = (
            g.groupby(level=0)
            .apply(
                lambda a: a.drop(columns="label").corrwith(a.label, method="spearman")
            )
            .mean()
        )
        candidates = mean.filter(regex="^rf_")
        forest = min(
            (s for s in candidates.index if candidates[s] >= candidates.max() - 0.0001),
            key=lambda s: (int(s.split("_")[1]), -int(s.split("_")[2])),
        )
        ridge = max(
            a for s, a in RIDGES.items() if mean[s] >= mean[list(RIDGES)].max() - 0.0001
        )
        _, depth, leaf = forest.split("_")
        model = RandomForestRegressor(
            n_estimators=300,
            max_features=1.0,
            random_state=42,
            max_depth=int(depth),
            min_samples_leaf=int(leaf),
            bootstrap=True,
            max_samples=int(0.8 * len(train)),
            n_jobs=1,
        )
        residual = (
            model.fit(x, y, sample_weight=w).predict(xt)
            - scores.loc[test, "RF3"].to_numpy()
        )
        errors = []
        for j in (1, 2, 3):
            pred = ridge_predict(x[:, :j], y, w, xt[:, :j], ridge)
            errors.append(
                abs(pred - scores.loc[test, "RIDGE" + str(j)].to_numpy()).max()
            )
        assert max(errors) < 1e-10 and abs(residual).max() < 1e-10
        return {
            "year": year,
            "first_signal": at,
            "last_exit": train.t_exit.max(),
            "train_rows": len(train),
            "inner_months": history.index.get_level_values(0).nunique(),
            "test_rows": test.sum(),
            "ridge": ridge,
            "forest": forest,
            "max_error_ridge": max(errors),
            "max_error_forest": abs(residual).max(),
        }

    with threadpool_limits(limits=1), ThreadPoolExecutor(3) as pool:
        a = pd.DataFrame(pool.map(fit, [2020, 2021, 2022]))
    dump(a, dest, "fit_check")
    print(a.to_string())


if __name__ == "__main__":
    main()
