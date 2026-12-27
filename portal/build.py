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
BASE = ROOT / "output/tables"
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
    from tools.tasks import SOURCE, check

    read(SOURCE)
    tasks = check()
    docs = {}
    pages = {
        "overview": ROOT / "README.md",
        "guide": ROOT / "docs/GUIDE.md",
        "roadmap": ROOT / "docs/README.md",
        "plan": ROOT / "docs/PLAN.md",
        "findings": ROOT / "output/README.md",
        "diagnosis": ROOT / "output/report/diagnosis/README.md",
        "preflight": ROOT / "docs/PREFLIGHT.md",
        "study": ROOT / "output/report/study/README.md",
        "extension": ROOT / "output/report/models/README.md",
        "baseline": ROOT / "output/REVIEW.md",
        "work": ROOT / "CONTRIBUTING.md",
        "pilot": ROOT / "docs/PILOT.md",
    }
    routes = {p: k for k, p in pages.items()}
    for name, path in pages.items():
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
        if name in ("roadmap", "baseline", "findings", "extension", "study", "diagnosis", "preflight"):

            def public_link(m, base=path.parent):
                target = (base / m[2]).resolve()
                rel = target.relative_to(ROOT).as_posix()
                if target in routes:
                    url = PUBLIC_SITE + "#" + routes[target]
                elif target.exists() and rel.split("/")[0] in {
                    "docs",
                    "output",
                    "Code",
                    "records",
                }:
                    kind = "tree" if target.is_dir() else "blob"
                    url = f"https://github.com/Sadami3066/finance-ml-group-project/{kind}/main/{rel}"
                else:
                    raise ValueError(f"Unknown public link: {rel}")
                return f"[{m[1]}]({url})"

            raw = re.sub(r"\[([^\]]+)\]\((?!https://)([^)]+)\)", public_link, raw)
        if "<" in raw or re.search(r"\]\((?!https://)", raw):
            raise ValueError("Only plain Markdown and HTTPS links allowed")
        docs[name] = markdown.markdown(
            raw, extensions=["tables", "fenced_code", "sane_lists"]
        )
        docs[name] = docs[name].replace(f'href="{PUBLIC_SITE}#', 'href="#')
    months = list(csv.DictReader(io.StringIO(read(BASE / "monthly_ic.csv"))))
    paths = list(csv.DictReader(io.StringIO(read(BASE / "portfolios.csv"))))
    if [r["ym"] for r in months] != [
        f"{y}{m:02}" for y in range(2020, 2023) for m in range(1, 13)
    ]:
        raise ValueError("Development months expected")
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
    # Publish only the five registered costs under the median assumption.
    extension = {}
    for row in csv.DictReader(
        io.StringIO(read(ROOT / "output/report/models/costs.csv"))
    ):
        if row["assumption"] != "median":
            continue
        if (
            row["score"]
            not in ("EP", "EQ3", "RIDGE3", "RF3", "GB", "LAMBDA", "MATCHED")
            or row["policy"] not in ("standard", "buffer")
            or row["months"] != "36"
            or row["bps"] not in ("0", "5", "10", "20", "50")
        ):
            raise ValueError("Unexpected extension scenario")
        key = "_".join(row[name] for name in ("score", "policy", "bps"))
        if key in extension:
            raise ValueError("Duplicate extension path")
        extension[key] = [float(row[name]) for name in ("cagr", "turnover", "drawdown")]
    if len(extension) != 70:
        raise ValueError("Incomplete cost comparison")
    panel["extension"] = extension
    contrasts = list(csv.DictReader(io.StringIO(read(BASE / "paired.csv"))))
    if [r["pair"] for r in contrasts] != ["P1", "P2", "P3", "P4"]:
        raise ValueError("Expected only the four primary comparisons")
    panel["differences"] = [float(r["mean"]) for r in contrasts]
    report = (HERE / "validation.html").read_bytes()
    if (
        hashlib.sha256(report).hexdigest()
        != "fc3a50dd71d8709441d8118f3dbd83d763b0950aa45a4cbe47d1fe4be82e4a97"
    ):
        raise ValueError("Review pilot report before publishing a different file")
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
