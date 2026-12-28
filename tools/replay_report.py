"""Replay published development tables from a clean copy and approved local inputs."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = [
    "runs/baseline/features.parquet",
    "runs/baseline/coverage.csv",
    ".private/provenance/results/features.parquet",
    ".private/provenance/results/nodes.csv",
    ".private/provenance/results/monthly.csv",
    ".private/provenance/refit/base/grid.parquet",
    ".private/provenance/refit/base/folds.csv",
    ".private/provenance/refit/base/scores.parquet",
    ".private/provenance/refit/base/inner.csv",
    ".private/provenance/refit/eval/base/ideal_monthly.csv",
]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(cached):
    os.chdir(ROOT)
    if (ROOT / ".git").exists() or any(
        (ROOT / f).exists() for f in ("runs", ".private", "data")
    ):
        raise ValueError(
            "Use a fresh unpacked Code directory without runs, data or .private"
        )
    if not __debug__:
        raise ValueError("Use a Python interpreter with assertions enabled")
    cache = cached.resolve()
    paths = list(INPUTS)
    for folder in [".private/provenance/quotes", ".private/study/daily"]:
        for path in sorted((cache / folder).iterdir()):
            if path.name in ["manifest.json", "sample.txt"] or path.suffix == ".csv":
                paths.append(str(path.relative_to(cache)))
    for name in paths:
        p = cache / name
        if not p.is_file() or not p.resolve().is_relative_to(cache):
            raise ValueError(name)
    for name in paths:
        p = ROOT / name
        p.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(cache / name, p)
    dest = ROOT / ".private/replay"
    dest.mkdir()
    (dest / "inputs.json").write_text(
        json.dumps({p: digest(ROOT / p) for p in paths}, indent=2),
        encoding="utf-8",
    )

    def step(module, *args):
        print("Running", module, flush=True)
        subprocess.run([sys.executable, "-m", "tools." + module, *args], check=True)

    checks = {}

    def compare(file, ref):
        if digest(file) != digest(ref):
            raise ValueError(f"Report mismatch: {ref}")
        checks[str(ref)] = digest(file)

    def folder(actual, expected):
        for f in sorted(actual.glob("*.csv")):
            compare(f, Path("output/report") / expected / f.name)

    step("report_sample", dest / "funnel.csv")
    compare(dest / "funnel.csv", Path("output/report/funnel.csv"))
    scores = Path(".private/models/eval01")
    step("models.fit", dest / "fit")
    step("models.evaluate", dest / "fit", scores)
    step("models.tails", scores, dest / "tails")
    folder(scores / "public", "models")
    folder(dest / "tails", "models")
    step("diagnosis.snapshot", "--local")
    step("study.full", dest / "full")
    folder(dest / "full/public", "study")
    step("study.daily", Path(".private/study/recheck"))
    folder(Path(".private/study/recheck/public"), "study")
    with (dest / "review.csv").open("w", encoding="utf-8") as f:
        subprocess.run(
            [sys.executable, "-m", "tools.study.review"], stdout=f, check=True
        )
    compare(dest / "review.csv", Path("output/report/study/review.csv"))
    for task in ("daily", "settle", "exposure", "shift", "check_fit"):
        step("diagnosis." + task, dest / task)
        folder(dest / task, "diagnosis")
    expected = {
        str(p)
        for d in ["models", "study", "diagnosis"]
        for p in (Path("output/report") / d).glob("*.csv")
    }
    if set(checks) != expected | {"output/report/funnel.csv"}:
        raise ValueError("Report coverage changed")
    (dest / "checked.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
    print(len(checks), "CSV files matched exactly")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", required=True, type=Path)
    run(parser.parse_args().cache.resolve())
