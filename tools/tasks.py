"""Shared task registry for the repository and public dashboard. Standard library only."""

import argparse
import json
import re
from graphlib import TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/tasks.json"
INDEX = ROOT / "docs/TASKS.md"
TIERS = ("基础", "深化", "储备")
EXPERIMENTS = {"B0", "B1", "F1", "F2", "M1", "M2", "T1", "T2"}
MODULE = {"D": "数据", "F": "因子", "M": "模型", "P": "组合", "S": "统筹"}


def validate(rows):
    by_id = {}
    for t in rows:
        if set(t) != {
            "id",
            "module",
            "priority",
            "experiment",
            "status",
            "needs",
            "title",
            "inputs",
            "acceptance",
            "evidence",
        }:
            raise ValueError("Unexpected task fields")
        code = t["id"]
        if (
            not re.fullmatch("[DFMPS][0-9]{2}", code)
            or code in by_id
            or MODULE[code[0]] != t["module"]
        ):
            raise ValueError(f"Bad task ID or module: {code}")
        if t["priority"] not in TIERS or t["status"] not in {
            "计划",
            "进行中",
            "待复核",
            "已完成",
            "受阻",
        }:
            raise ValueError(f"Unknown tier or status: {code}")
        for key in ("title", "inputs", "acceptance", "experiment"):
            if not t[key].strip() or re.search(r"[<>|\n]|/home/|wxid_", t[key]):
                raise ValueError(f"Review public task text: {code}")
        proof = t["evidence"]
        if t["status"] in {"待复核", "已完成"} and not proof:
            raise ValueError(f"Missing evidence: {code}")
        if proof and (
            not re.fullmatch(
                r"(?:records|output/tables|output/report|docs)/[a-zA-Z0-9_./-]+", proof
            )
            or ".." in proof
            or "/final/" in proof
            or "/archive/" in proof
            or not (ROOT / proof).is_file()
            or not (ROOT / proof).resolve().is_relative_to(ROOT)
        ):
            raise ValueError(f"Check shared evidence path: {code}")
        by_id[code] = t
    if not EXPERIMENTS.issubset({r["experiment"] for r in rows}):
        raise ValueError("Missing a registered comparison")
    for code, t in by_id.items():
        if not isinstance(t["needs"], list) or not set(t["needs"]).issubset(by_id):
            raise ValueError(f"Missing dependency: {code}")
    tuple(TopologicalSorter({k: t["needs"] for k, t in by_id.items()}).static_order())
    return by_id


def load():
    rows = json.loads(SOURCE.read_text(encoding="utf-8"))
    by_id = validate(rows)
    for t in rows:
        waiting = [k for k in t["needs"] if by_id[k]["status"] != "已完成"]
        t["waiting"] = waiting
        t["ready"] = not waiting and t["status"] == "计划"
    return rows


def render(rows):
    lines = [
        "# 研究任务",
        "",
        "先读[研究总纲](README.md)和[详细实验设计](PLAN.md)。点击编号查看看板。公开 Issue 记录认领，复核证据按[模板](../records/reviews/README.md)提交。任务依赖表示产物交接顺序，不按天排期。",
        "",
        "可认领表示前置任务已满足，实际负责人以同号 Issue 为准。待复核表示已有材料，仍需另一人检查。按基础、深化、储备分组。实验编号对应研究计划，任务编号用于认领。",
        "",
        "修改 [tasks.json](tasks.json) 后执行 `python3 tools/tasks.py --write`。本页和工作台共用这一份记录。",
    ]
    for tier in TIERS:
        lines.extend(
            [
                "",
                f"## {tier}",
                "",
                "| 任务 | 实验 | 进度 | 输入与验收 |",
                "| --- | --- | --- | --- |",
            ]
        )
        for t in rows:
            if t["priority"] != tier:
                continue
            key = t["id"]
            state = "可认领" if t["ready"] else t["status"]
            if t["waiting"]:
                state += " · 等待 " + "、".join(t["waiting"])
            if t["evidence"]:
                state += f" · [依据](../{t['evidence']})"
            lines.append(
                f"| [{key}](https://sadami3066.github.io/finance-ml-group-project/#tasks/{key}) {t['title']} | {t['experiment']} | {state} | {t['inputs']}。{t['acceptance']} |"
            )
    return "\n".join(lines) + "\n"


def check():
    rows = load()
    if INDEX.read_text(encoding="utf-8") != render(rows):
        raise ValueError("Refresh task index with python3 tools/tasks.py --write")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    if parser.parse_args().write:
        INDEX.write_text(render(load()), encoding="utf-8")
    rows = check()
    print(len(rows), "tasks. Ready:", ", ".join(t["id"] for t in rows if t["ready"]))
