"""Offline checks for a clean checkout. Only --history requires Git history."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from tools import review_baseline, tasks

BEFORE_MOVE = "c788cdd4bc89cf92df7720eaccf5518111dcbc98"
OUT = ROOT / "output"


def check_history():
    def previous(path):
        return subprocess.check_output(
            ["git", "show", f"{BEFORE_MOVE}:{path}"], cwd=ROOT
        )

    manifest = json.loads(previous("records/v1_snapshot.json"))
    for path, expected in manifest["files"].items():
        if hashlib.sha256(previous(path)).hexdigest() != expected:
            raise ValueError(f"Unexpected historical evidence: {path}")
    if (ROOT / "records/archive/validation.html").read_bytes() != previous(
        "output/presentation/v1/validation.html"
    ):
        raise ValueError("Historical report changed")
    print("Verified historical files:", len(manifest["files"]))


def check_readme(text):
    source = OUT / "report/forward/holdout/core_summary.csv"
    with source.open(encoding="utf-8") as f:
        paths = {r["score"]: r for r in csv.DictReader(f) if r["mode"] == "standard"}
    vw_source = OUT / "report/forward/diagnostics/weighting_summary.csv"
    with vw_source.open(encoding="utf-8") as f:
        vw = {
            r["score"]: r
            for r in csv.DictReader(f)
            if r["period"] == "holdout" and r["weight"] == "VW" and r["bps"] == "10"
        }
    alpha_source = OUT / "report/forward/diagnostics/alpha_regression.csv"
    with alpha_source.open(encoding="utf-8") as f:
        alphas = {
            r["score"]: r
            for r in csv.DictReader(f)
            if r["period"] == "holdout"
            and r["weight"] == "VW"
            and r["bps"] == "10"
            and r["factor_set"] == "VW"
            and r["spec"] == "three_factor"
        }
    for label, score in [
        ("单 EP", "EP"),
        ("三因子 Ridge", "R3"),
        ("三因子随机森林", "RF3"),
        ("七因子 Ridge", "R7"),
        ("七因子随机森林", "RF7"),
        ("七因子 LightGBM", "GB7"),
        ("全池等权持有", "POOL"),
    ]:
        row = paths[score]
        rank = "—" if score == "POOL" else f"{float(row['ic']):.4f}"
        vw_net = f"{float(vw[score]['cagr']):.2%}"
        alpha_str = "—" if score == "POOL" else f"{float(alphas[score]['alpha_ann']):+.2%}"
        values = (
            [label, rank]
            + [f"{float(row[k]):.2%}" for k in ("net", "turnover", "drawdown")]
            + [vw_net, alpha_str]
        )
        expected = "| " + " | ".join(values) + " |"
        if text.replace("−", "-").splitlines().count(expected) != 1:
            raise ValueError(f"Review README against holdout: {expected}")


def check_links():
    docs = list(ROOT.glob("*.md"))
    for folder in ("docs", "output", "records", "tools", "portal", "Code", ".github"):
        docs.extend(
            p
            for p in (ROOT / folder).rglob("*.md")
            if not {"final", "submission", "samples"}.intersection(
                p.relative_to(ROOT).parts
            )
        )
    for doc in docs:
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            if link.startswith(("https://", "http://", "#")):
                continue
            dest = (doc.parent / link.split("#")[0]).resolve()
            if not dest.is_relative_to(ROOT) or not dest.exists():
                raise ValueError(f"{doc.relative_to(ROOT)} missing {link}")
    print(f"Local links OK in {len(docs)} documents.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--history", action="store_true", help="Check the original pilot via Git"
    )
    args = parser.parse_args()
    for area in ("presentation", "report"):
        if (
            not (OUT / area / "README.md").is_file()
            or not (OUT / area / "final").is_dir()
        ):
            raise ValueError(f"Missing delivery entry: {area}")
    for path in OUT.rglob("*"):
        rel = path.relative_to(OUT)
        if "final" in rel.parts or rel.parts[0] == "submission":
            continue
        if (
            path.is_dir() and re.fullmatch(r"v\d+", path.name, re.IGNORECASE)
        ) or path.suffix.lower() in {
            ".ppt",
            ".pptx",
            ".pdf",
            ".doc",
            ".docx",
            ".odp",
            ".odt",
        }:
            raise ValueError(f"Use Git for history and final/ for manuscripts: {rel}")
    rows = tasks.check()
    if review_baseline.OUT.read_text(encoding="utf-8") != review_baseline.render():
        raise ValueError("Refresh with python3 tools/review_baseline.py --write")
    check_readme((ROOT / "README.md").read_text(encoding="utf-8"))
    check_links()
    print(f"{len(rows)} tasks, delivery entries and baseline tables OK.")
    if args.history:
        check_history()


if __name__ == "__main__":
    main()
