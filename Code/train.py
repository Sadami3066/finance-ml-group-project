import argparse
import importlib.metadata
import json
import platform
from pathlib import Path

import yaml

from .models import fit
from .panel import prepare
from .sources import RAW, digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    out = Path("runs") / args.run
    if not args.run.isidentifier():
        raise ValueError("Use an identifier as run name")
    out.mkdir(parents=True, exist_ok=False)
    spec = Path("configs/research_spec.yaml")
    cfg = yaml.safe_load(spec.read_text(encoding="utf-8"))
    files = [
        *RAW.rglob("*.meta.json"),
        *Path("Code").glob("*.py"),
        spec,
        Path("requirements.txt"),
    ]
    manifest = {
        "stage": "development_only",
        "python": platform.python_version(),
        "versions": {
            lib: importlib.metadata.version(lib)
            for lib in ["pandas", "numpy", "scikit-learn", "pyarrow"]
        },
        "files": {str(f): digest(f.read_bytes()) for f in sorted(files)},
        "sources": [
            json.loads(f.read_text(encoding="utf-8")) for f in sorted(RAW.rglob("*.meta.json"))
        ],
    }
    (out / "inputs.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    d, p, a = prepare()
    a.to_csv(out / "coverage.csv")
    d.to_parquet(out / "development.parquet", index=False)
    p.to_parquet(out / "features.parquet", index=False)
    fit(p, cfg["models"], out, args.workers)


if __name__ == "__main__":
    main()
