"""Offline checks for a clean checkout. Only --history requires Git history."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from statistics import mean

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
    if (ROOT / "portal/validation.html").read_bytes() != previous(
        "output/presentation/v1/validation.html"
    ):
        raise ValueError("Historical report changed")
    print("Verified historical files:", len(manifest["files"]))


def check_readme(text):
    ic = review_baseline.read("monthly_ic")
    paths = {
        (r["score"], r["policy"]): r
        for r in review_baseline.read("portfolios")
        if r["bps"] == "10" and r["assumption"] == "median"
    }
    for label, score, policy in [
        ("单 EP", "EP", "standard"),
        ("三因子等权打分", "EQ3", "standard"),
        ("三因子 Ridge", "RIDGE3", "standard"),
        ("三因子随机森林", "RF3", "standard"),
        ("随机森林加缓冲", "RF3", "buffer"),
        ("全池等权持有", "POOL_EW", "standard"),
    ]:
        row = paths[score, policy]
        rank = "—" if score == "POOL_EW" else f"{mean(float(m[score]) for m in ic):.4f}"
        values = [label, rank] + [
            f"{float(row[k]):.2%}" for k in ("cagr", "monthly_turnover", "max_drawdown")
        ]
        expected = "| " + " | ".join(values) + " |"
        if text.replace("−", "-").splitlines().count(expected) != 1:
            raise ValueError(f"Review README against output/tables: {expected}")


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
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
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
    if review_baseline.OUT.read_text() != review_baseline.render():
        raise ValueError("Refresh with python3 tools/review_baseline.py --write")
    check_readme((ROOT / "README.md").read_text())
    check_links()
    print(f"{len(rows)} tasks, delivery entries and baseline tables OK.")
    if args.history:
        check_history()


if __name__ == "__main__":
    main()
