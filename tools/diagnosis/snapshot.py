"""Review snapshot only. It cannot enable or load a formal test."""

import hashlib
import json
import sys
from pathlib import Path

PUBLIC = Path("output/report/diagnosis")
FILES = [
    "configs/research_spec.yaml",
    "configs/development.yaml",
    "docs/EXPERIMENT_PROTOCOL.md",
    "docs/DATA_CONTRACT.md",
    "docs/PLAN.md",
    "docs/PREFLIGHT.md",
    "records/decisions/012-diagnosis.md",
    "Code/inference.py",
    "Code/settlement.py",
    "Code/forward_fit.py",
    "Code/forward_eval.py",
    "Code/panel.py",
    "Code/models.py",
    "Code/portfolio.py",
    "tools/models/fit.py",
    "tools/models/evaluate.py",
    "tools/models/tails.py",
    "tools/gaps/audit.py",
    "tools/study/full.py",
    "tools/study/daily.py",
    "output/report/models/candidates.csv",
    "output/report/study/primary.csv",
]
LOCAL = [
    ".private/provenance/results/features.parquet",
    ".private/provenance/results/nodes.csv",
    ".private/provenance/refit/base/grid.parquet",
    ".private/provenance/refit/base/scores.parquet",
    ".private/models/eval01/scores.parquet",
    ".private/models/eval01/targets.parquet",
    ".private/study/daily/manifest.json",
    ".private/provenance/quotes/manifest.json",
]


def hashed(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    files = (
        [Path(s) for s in FILES]
        + sorted(PUBLIC.glob("*.csv"))
        + sorted(Path("tools/diagnosis").glob("*.py"))
    )
    return {
        "status": "development_review_only",
        "test_enabled": False,
        "public": {str(p): hashed(p) for p in files},
        "local": {s: hashed(Path(s)) for s in LOCAL},
    }


def verify(data, local=False):
    if data["status"] != "development_review_only" or data["test_enabled"] is not False:
        raise ValueError("Unexpected snapshot status")
    for key in ["public", "local"] if local else ["public"]:
        for file, expected in data[key].items():
            if hashed(Path(file)) != expected:
                raise ValueError(f"Snapshot mismatch: {file}")


if __name__ == "__main__":
    path = PUBLIC / "snapshot.json"
    if sys.argv[1:] == ["--create"]:
        payload = build()
        with path.open("x", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.write("\n")
    elif sys.argv[1:] not in ([], ["--local"]):
        raise ValueError("Unknown option")
    verify(json.loads(path.read_text(encoding="utf-8")), "--local" in sys.argv)
    print("Review snapshot matches. Formal testing disabled.")
