"""Build a portable report containing only aggregates, no security-level records."""

import argparse
import json
from pathlib import Path

import pandas as pd

from .models import X, rank_ic
from .verify import check


def render(src, dest):
    check(src)
    ev = src / "evaluation"
    scores = pd.read_parquet(src / "scores.parquet")
    summary = pd.read_csv(ev / "ideal_summary.csv")
    metrics = pd.read_csv(ev / "metrics.csv", index_col=0)
    coverage = pd.read_csv(src / "coverage.csv", index_col=0).loc[202001:]
    yearly = pd.read_csv(ev / "yearly_ic.csv", index_col=0)
    factor_ic = rank_ic(scores, X)
    annual = factor_ic.groupby(factor_ic.index.str[:4]).mean()
    all_ic = pd.read_csv(ev / "monthly_ic.csv", index_col=0)
    grid = (
        pd.read_csv(ev / "quintiles.csv")
        .groupby(["score", "q"])["mean"]
        .mean()
        .unstack()
    )
    data = {
        "coverage": coverage.sum().to_dict(),
        "months": len(coverage),
        "metrics": metrics.to_dict("index"),
        "years": yearly.to_dict("index"),
        "ic": all_ic.to_dict("list"),
        "factor": annual.to_dict("index"),
        "groups": grid.to_dict("index"),
        "cost": summary.to_dict("records"),
        "params": json.loads((src / "selection.json").read_text(encoding="utf-8")),
    }
    payload = json.dumps(data, default=int).replace("NaN", "null")
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    dest.parent.mkdir(exist_ok=True, parents=True)
    with dest.open("x", encoding="utf8") as out:
        out.write(template.replace("__DATA__", payload))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    render(Path("runs") / args.run, args.dest)
