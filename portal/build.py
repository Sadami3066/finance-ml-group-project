"""Make one offline dashboard. Publish only reviewed text and fixed aggregate files."""

import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"
HERE = ROOT / "portal"
BASE = ROOT / "output/report/v2/runs/dev2main01"
PUBLIC_SITE = "https://sadami3066.github.io/finance-ml-group-project/"


def read(path):
    s = path.read_text(encoding="utf8")
    if re.search(
        r"/home/|wxid_|gh[pousr]_[A-Za-z0-9]{20,}|@qq\.com|BEGIN .*PRIVATE KEY", s
    ):
        raise ValueError(f"Review public content of {path.name}")
    return s


def build():
    sys.path.insert(0, str(ROOT))
    from research.registry import SOURCE, check

    read(SOURCE)
    tasks = check()
    docs = {}
    for name, path in {
        "overview": ROOT / "README.md",
        "guide": HERE / "guide.md",
        "roadmap": ROOT / "RESEARCH_PLAN.md",
        "plan": ROOT / "docs/V2.md",
        "findings": ROOT / "docs/FINDINGS.md",
        "baseline": ROOT / "output/report/v2/BASELINE.md",
        "work": ROOT / "CONTRIBUTING.md",
        "pilot": ROOT / "docs/PILOT.md",
    }.items():
        raw = read(path)
        if name == "overview":
            # Publish only the shared introduction, never the setup instructions.
            start, end = "<!-- overview:start -->", "<!-- overview:end -->"
            if (
                raw.count(start) != 1
                or raw.count(end) != 1
                or raw.index(start) >= raw.index(end)
            ):
                raise ValueError("Expected one bounded README overview")
            raw = "# 研究回顾与下一步\n\n" + raw.split(start)[1].split(end)[0].strip()
        if name in ("roadmap", "baseline"):
            # Private relative links are only navigation hints for members.
            raw = re.sub(r"\[([^\]]+)\]\((?!https://)[^)]+\)", r"\1", raw)
        if "<" in raw or re.search(r"\]\((?!https://)", raw):
            raise ValueError("Only plain Markdown and HTTPS links allowed")
        docs[name] = markdown.markdown(
            raw, extensions=["tables", "fenced_code", "sane_lists"]
        )
    # Keep README links usable from the downloaded dashboard as well.
    docs["overview"] = docs["overview"].replace(f'href="{PUBLIC_SITE}#', 'href="#')
    months = list(csv.DictReader(io.StringIO(read(BASE / "monthly_ic.csv"))))
    paths = list(csv.DictReader(io.StringIO(read(BASE / "portfolios.csv"))))
    if [r["ym"] for r in months] != [
        f"{y}{m:02}" for y in range(2020, 2023) for m in range(1, 13)
    ]:
        raise ValueError("V2 development months expected")
    ic = {
        k: [float(r[k]) for r in months]
        for k in ["EP", "EQ3", "RIDGE1", "RIDGE3", "RF3"]
    }
    if any(not -1 <= x <= 1 for col in ic.values() for x in col):
        raise ValueError("Bad IC")
    summary = {}
    for r in paths:
        if (
            r["score"] not in ("EP", "EQ3", "RIDGE3", "RF3", "POOL_EW")
            or r["policy"] not in ("standard", "buffer")
            or r["assumption"] not in ("median", "down30", "up30")
            or r["bps"] not in ("0", "5", "10", "20", "50")
        ):
            continue
        tag = "_".join(r[k] for k in ("score", "policy", "assumption", "bps"))
        summary[tag] = [
            float(r[k]) for k in ("cagr", "monthly_turnover", "max_drawdown")
        ]
    if len(summary) != 135:
        raise ValueError("Incomplete simulation summary")
    panel = {
        "ic": ic,
        "paths": summary,
        "n": sum(int(r["size"]) for r in months),
        "valid": sum(int(r["count"]) for r in months),
    }
    contrasts = list(csv.DictReader(io.StringIO(read(BASE / "paired.csv"))))
    if [r["pair"] for r in contrasts] != ["P1", "P2", "P3", "P4"]:
        raise ValueError("Expected only the four primary comparisons")
    panel["differences"] = [float(r["mean"]) for r in contrasts]
    report = (ROOT / "output/presentation/v1/validation.html").read_bytes()
    if (
        hashlib.sha256(report).hexdigest()
        != "fc3a50dd71d8709441d8118f3dbd83d763b0950aa45a4cbe47d1fe4be82e4a97"
    ):
        raise ValueError("Review V1 report before publishing a different file")
    data = json.dumps(
        {"docs": docs, "tasks": tasks, "panel": panel},
        ensure_ascii=False,
        allow_nan=False,
    ).replace("<", "\\u003c")
    template = read(HERE / "template.html")
    assert template.count("__PORTAL_DATA__") == 1
    if OUT.exists() and any(
        p.name not in {"index.html", "validation.html"} or p.is_symlink()
        for p in OUT.iterdir()
    ):
        raise ValueError("Unexpected deployment files")
    OUT.mkdir(exist_ok=True)
    (OUT / "index.html").write_text(
        template.replace("__PORTAL_DATA__", data), encoding="utf8"
    )
    (OUT / "validation.html").write_bytes(report)


if __name__ == "__main__":
    build()
