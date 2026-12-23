"""Make one offline dashboard. Publish only reviewed text and fixed aggregate files."""

import csv
import hashlib
import io
import json
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"
HERE = ROOT / "portal"
BASE = ROOT / "output/report/v2/runs/dev2main01"


def read(path):
    s = path.read_text(encoding="utf8")
    if re.search(
        r"/home/|wxid_|gh[pousr]_[A-Za-z0-9]{20,}|@qq\.com|BEGIN .*PRIVATE KEY", s
    ):
        raise ValueError(f"Review public content of {path.name}")
    return s


def build():
    docs = {}
    for name, path in {
        "guide": HERE / "guide.md",
        "roadmap": ROOT / "RESEARCH_PLAN.md",
        "plan": ROOT / "docs/V2.md",
        "findings": ROOT / "docs/FINDINGS.md",
        "work": ROOT / "CONTRIBUTING.md",
        "pilot": ROOT / "docs/PILOT.md",
    }.items():
        raw = read(path)
        if name == "roadmap":
            # Private relative links are only navigation hints for members.
            raw = re.sub(r"\[([^\]]+)\]\((?!https://)[^)]+\)", r"\1", raw)
        if "<" in raw or re.search(r"\]\((?!https://)", raw):
            raise ValueError("Only plain Markdown and HTTPS links allowed")
        docs[name] = markdown.markdown(
            raw, extensions=["tables", "fenced_code", "sane_lists"]
        )
    tasks = json.loads(read(HERE / "tasks.json"))
    if len({t[0] for t in tasks}) != len(tasks):
        raise ValueError("Duplicate task")
    for row in tasks:
        if (
            len(row) != 6
            or not re.fullmatch(r"[DMPS]\d\d", row[0])
            or row[1] not in ["统筹", "模型", "数据", "组合"]
            or row[2] not in ["计划", "进行中", "待复核", "已完成", "受阻"]
            or not all(isinstance(i, str) and i.strip() and "<" not in i for i in row)
        ):
            raise ValueError("Bad task record")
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
