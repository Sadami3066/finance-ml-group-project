"""Render a self-contained chapter from the current 3+7 research snapshot and 016 diagnostics."""

import ast
import csv
import hashlib
import json
import re
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
FORWARD = ROOT / "output/report/forward"
PAGES = {
    "index": ("概览", "多因子选股的预测能力与投资价值", ""),
    "design": (
        "设计",
        "怎样把选股问题拆成四次比较？",
        "从同一个月的股票排名出发，依次改变输入、算法和换仓规则。每次比较都保留一个能解释差异的参照。",
    ),
    "sample": (
        "因子",
        "一条股票月记录是怎样形成的？",
        "用一次真实的选股日历，追踪财报、行情和收益在什么时间变得可用。再看三因子与七因子各自表达了什么。",
    ),
    "models": (
        "模型",
        "模型排得更准，组合就赚得更多吗？",
        "逐月对照预测排名与持仓收益，打开三因子随机森林胜过岭回归的黑箱，并比较七因子扩展。",
    ),
    "style": (
        "风格",
        "收益来自选股，还是偏好小盘股？",
        "固定每只股票的预测分数，依次用市值分组、剔除小盘、得分中性化、市值加权与三因子 Alpha 检验真实选股能力。",
    ),
    "trading": (
        "交易",
        "少换一次仓，能省下多少钱？",
        "持仓缓冲会节省交易费，也会让组合继续持有部分排名下滑的股票。结合信号衰减与成本网格评估净收益。",
    ),
    "tables": (
        "数据",
        "公开数据与复核表",
        "查阅开发期与留出期的 45 张汇总表（含 015 主表与 016 事后金融诊断）。可按字段筛选和下载，不含逐股明细。",
    ),
    "code": (
        "代码",
        "从数据处理到统计检验",
        "按研究步骤阅读实际运行的 Python 函数。每段代码均校验冻结哈希并跳转到对应版本的源文件。",
    ),
}
CORE_TABLES = {
    "sample": "逐月样本覆盖",
    "core_folds": "主样本训练边界",
    "core_summary": "主样本模型汇总",
    "core_monthly": "主样本逐月表现",
    "differences": "四项逐月差",
    "paired": "四项差异与分年结果",
    "inference": "正式排名推断",
    "styles": "七因子风格逐月路径",
    "style_summary": "七因子风格对照汇总",
    "style_pairs": "七因子相对 EP 的风格差异",
    "trades": "交易与留存",
    "costs": "费率和缺失压力",
    "execution_audit": "成交行情核查",
}
DIAG_TABLES = {
    "weighting_summary": "016 · 等权与市值加权汇总",
    "alpha_regression": "016 · 面板内三因子 Alpha 回归",
    "p2_style_summary": "016 · 主比较 RF3/R3 风格汇总",
    "p2_style_pairs": "016 · 主比较 RF3/R3 风格配对差",
    "size_weights": "016 · 持仓市值五分组权重",
    "mechanism_1d": "016 · P2 单因子五分组响应机制",
    "r2_oos": "016 · 样本外收益预测 R²",
    "quintiles": "016 · 五分组收益与单调性",
    "ic_decay": "016 · 远期非重叠 IC 衰减",
    "stress_events": "016 · 2021 与 2024 极端冲击切片",
}
TABLES = {**CORE_TABLES, **DIAG_TABLES}
SCRIPTS = {
    "design": ["paired", "inference"],
    "sample": ["sample", "core_folds"],
    "models": [
        "core_summary",
        "differences",
        "paired",
        "weighting_summary",
        "mechanism_1d",
        "r2_oos",
        "quintiles",
    ],
    "style": [
        "style_summary",
        "styles",
        "p2_style_summary",
        "weighting_summary",
        "alpha_regression",
        "size_weights",
    ],
    "trading": ["costs", "execution_audit", "ic_decay"],
    "tables": list(TABLES),
}
FUNCTIONS = [
    (
        "Code/panel.py",
        "asof_roe",
        "财报何时可用",
        "只向后寻找已公告的年报。剔除同日公告，并将超过 550 天的 ROE 置空。",
    ),
    (
        "tools/forward/data.py",
        "history",
        "滞后反转与波动",
        "收益矩阵回退两个月，取连续 11 个已结算月份，并用复利乘积核对动量。",
    ),
    (
        "tools/forward/data.py",
        "standardize",
        "逐月预处理",
        "每列按当月截面处理。EP 已经缩尾，其余先裁剪至 1% 和 99% 分位再标准化。",
    ),
    (
        "tools/forward/score.py",
        "split",
        "年度时间切分",
        "训练收益必须在该年第一张选股名单形成前结算。样本权重让每个月等权。",
    ),
    (
        "Code/forward_fit.py",
        "choose",
        "参数选择",
        "比较内部验证的月均 Rank IC，差在容差内时优先更强惩罚或更简单的树。",
    ),
    (
        "tools/models/fit.py",
        "query_labels",
        "排序学习标签（负面案例）",
        "以月份为查询组，将已结算收益按平均名次分为五档，验证分组边界。",
    ),
    (
        "tools/study/cross.py",
        "predict",
        "四种模型的预测",
        "Ridge 与森林复用原训练函数。两种提升树共用框架，排序模型另给分组和等级。",
    ),
    (
        "tools/forward/score.py",
        "fit",
        "年度拟合与保存",
        "固定参数后逐年重训。先保存分数，评价阶段才计算模型表现。",
    ),
    (
        "Code/models.py",
        "rank_ic",
        "排序准确度",
        "剔除没有收益标签的评价行。分别按月取平均秩，再计算秩的相关系数。",
    ),
    (
        "tools/forward/eval.py",
        "styles",
        "市值与行业对照",
        "用同一组预测做四种实验，分组时在每个五分组内部取排名。",
    ),
    (
        "Code/portfolio.py",
        "select",
        "换仓与保留",
        "先从保留线内挑旧仓，再用最高分且尚未入选的股票补齐。",
    ),
    (
        "Code/portfolio.py",
        "rebalance",
        "费用和现金",
        "先卖后买，买入金额受扣费后现金约束，验证资产与费用相加等于调仓前净值。",
    ),
    (
        "Code/inference.py",
        "primary_statistics",
        "正式统计检验",
        "按完整月历检查配对，计算 HAC 标准误、连续块区间与 Holm 校正。",
    ),
]
REPO = "https://github.com/Sadami3066/finance-ml-group-project"
REV = "ba5a56c21b005ca09f977eb9266e65ec55608b3a"


def sources():
    result = []
    hashes = json.loads((FORWARD / "freeze.json").read_text(encoding="utf-8"))["inputs"]
    for path, name, title, note in FUNCTIONS:
        code = (ROOT / path).read_bytes()
        if hashlib.sha256(code).hexdigest() != hashes[path]:
            raise ValueError("Code differs from frozen version: " + path)
        lines = code.decode().splitlines()
        (node,) = [
            n
            for n in ast.parse(code).body
            if isinstance(n, ast.FunctionDef) and n.name == name
        ]
        start, end = node.lineno, node.end_lineno
        result.append(
            {
                "name": name,
                "title": title,
                "note": note,
                "path": path,
                "start": start,
                "source": "\n".join(lines[start - 1 : end]),
                "url": f"{REPO}/blob/{REV}/{path}#L{start}-L{end}",
            }
        )
    return result


def datasets():
    schema = json.loads((HERE / "schema.json").read_text(encoding="utf-8"))
    result = {}
    for period in ["holdout", "development"]:
        result[period] = {}
        for name in TABLES:
            if name == "inference" and period == "development":
                continue
            if name in CORE_TABLES:
                csv_path = FORWARD / period / (name + ".csv")
                with csv_path.open(encoding="utf8") as f:
                    head, *rows = csv.reader(f)
            else:
                csv_path = FORWARD / "diagnostics" / (name + ".csv")
                with csv_path.open(encoding="utf8") as f:
                    raw_head, *raw_rows = csv.reader(f)
                p_idx = raw_head.index("period")
                head = [c for i, c in enumerate(raw_head) if i != p_idx]
                rows = [
                    [v for i, v in enumerate(r) if i != p_idx]
                    for r in raw_rows
                    if r[p_idx] == period
                ]
            if head != schema[period][name] or not rows:
                raise ValueError("Unexpected public schema: " + name)
            for row in rows:
                if len(row) != len(head) or not all(
                    re.fullmatch(r"[a-zA-Z0-9_.+-]*", x) and not x.startswith("+")
                    for x in row
                ):
                    raise ValueError("Unexpected value in " + name)
            result[period][name] = [dict(zip(head, r, strict=True)) for r in rows]
    return result


def pack(obj):
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", "\\u003c")


def nav(key):
    links = "".join(
        f'<a href="{slug}.html"'
        + (' aria-current="page"' if slug == key else "")
        + f">{p[0]}</a>"
        for slug, p in PAGES.items()
    )
    return f'<nav aria-label="研究章节">{links}</nav><details class="dropdown"><summary>研究目录</summary><div>{links}</div></details>'


def render(key, template, db):
    label, title, desc = PAGES[key]
    number = list(PAGES).index(key)
    header = (
        template.split("<header>")[1]
        .split("</header>")[0]
        .replace("#top", "index.html")
    )
    payload = (
        sources()
        if key == "code"
        else {
            k: {n: v for n, v in tables.items() if n in SCRIPTS[key]}
            for k, tables in db.items()
        }
    )
    if key == "tables":
        payload["titles"] = TABLES
    body = (HERE / "pages" / (key + ".html")).read_text(encoding="utf-8")
    script = (HERE / "pages" / (key + ".js")).read_text(encoding="utf-8")
    css = (HERE / "style.css").read_text(encoding="utf-8") + (HERE / "reader.css").read_text(encoding="utf-8")
    shared = (HERE / "reader.js").read_text(encoding="utf-8")
    if key == "style":
        shared += "\n" + (HERE / "plot.js").read_text(encoding="utf-8")
        body = body.replace("{{PLOT}}", (HERE / "plot.html").read_text(encoding="utf-8"))
    prev = list(PAGES)[number - 1]
    after = list(PAGES)[(number + 1) % len(PAGES)]
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · 金融机器学习</title><style>{css}</style></head>
<body class="reader {key}" id="top"><header>{header.replace("{{NAV}}", nav(key))}</header>
<main class="wrap"><div class="hero"><div class="eyebrow"><i></i>研究详读　/　0{number}　{label}</div>
<h1>{title}</h1><p>{desc}</p></div>{body}</main>
<footer class="wrap"><a href="{prev}.html">← {PAGES[prev][0]}</a><a href="#top">回到顶部 ↑</a><a href="{after}.html">{PAGES[after][0]} →</a></footer>
<script>const data={pack(payload)};{shared}\n{script}</script></body></html>"""
