"""Record a unique, local, frozen run. Do not put raw predictions in output/."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from tools.forward.data import build, liquidity
from tools.forward.eval import evaluate
from tools.forward.score import FIXED, fit


def manifest():
    files = [
        "records/decisions/015-forward.md",
        "output/report/models/folds.csv",
        ".private/provenance/refit/base/inner.csv",
        ".private/provenance/results/features.parquet",
        "runs/baseline/features.parquet",
        "data/raw/ep_ml_panel.parquet",
    ]
    for pat in [
        "Code/*.py",
        "tools/forward/*.py",
        "tools/study/cross*.py",
        "tools/models/*.py",
        "tools/provenance/refit.py",
        "configs/*.yaml",
        "data/raw/extension/roe/*-??.json",
        "data/raw/market/*.parquet",
    ]:
        files.extend(str(f) for f in Path(".").glob(pat))

    def sha(f):
        with open(f, "rb") as h:
            return hashlib.file_digest(h, "sha256").hexdigest()

    return {f: sha(f) for f in sorted(files)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("stage", choices=["development", "freeze", "score", "evaluate"])
    ap.add_argument(
        "--development-panel",
        type=Path,
        default=Path(".private/fwd-dev01/panel.parquet"),
    )
    args = ap.parse_args()
    root = args.root
    if not root.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("private path")
    lock = root / "freeze.json"
    if args.stage in ("freeze", "development"):
        root.mkdir(parents=True)
        (root / "public").mkdir()
        if args.stage == "freeze":
            lock.write_text(
                json.dumps(
                    {
                        "utc": datetime.now(UTC).isoformat(),
                        "settings": FIXED,
                        "inputs": manifest(),
                    },
                    sort_keys=True,
                    indent=2,
                    encoding="utf-8",
                )
            )
            return
    else:
        if json.loads(lock.read_text(encoding="utf-8"))["inputs"] != manifest():
            raise ValueError("Frozen inputs changed")
        (root / (args.stage + ".start")).touch(exist_ok=False)
    dev = args.stage == "development"
    if args.stage != "evaluate":
        p = liquidity(*build("202212" if dev else "202512"))
        if not dev:
            old = pd.read_parquet(args.development_panel)
            pd.testing.assert_frame_equal(
                old,
                p[p.ym <= "202212"].reset_index(drop=True),
                check_dtype=False,
                rtol=1e-10,
                atol=1e-10,
            )
        p.to_parquet(root / "panel.parquet", index=False)
        for ext in [True, False]:
            fit(p, root, 2020 if dev else 2023, ext)
        if not dev:
            return
    evaluate(root, 2020 if dev else 2023)
    if dev:
        check_dev(root)


def check_dev(root):
    old = pd.read_csv("output/report/study/primary.csv")
    new = pd.read_csv(root / "public/differences.csv")
    np.testing.assert_allclose(new.to_numpy(), old.to_numpy(), atol=1e-10, rtol=0)
    old = pd.read_csv("output/report/cross/monthly.csv").query("inputs=='SP'")
    new = pd.read_csv(root / "public/styles.csv").query("mode=='raw'")
    for k, v in {"RIDGE3": "R7", "RF3": "RF7", "GB": "GB7", "LAMBDA": "LM7"}.items():
        cols = ["ic", "ret", "turnover"]
        np.testing.assert_allclose(
            old[old.model == k][cols], new[new.score == v][cols], atol=1e-10, rtol=0
        )


if __name__ == "__main__":
    main()
