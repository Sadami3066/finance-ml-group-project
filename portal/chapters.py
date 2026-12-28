"""Render a self-contained chapter from the current research snapshot."""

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
        "用一次真实的选股日历，追踪财报、行情和收益在什么时间变得可用。再看十一项输入各自表达了什么。",
    ),
    "models": (
        "模型",
        "模型排得更准，组合就赚得更多吗？",
        "逐月对照预测排名与持仓收益。三因子模型用于主检验，七因子与十一因子模型用来检验扩展信息的价值。",
    ),
    "style": (
        "风格",
        "收益来自选股，还是偏好小盘股？",
        "固定每只股票的预测分数，只改变哪些股票可以入选、怎样分组，以及是否调整行业和市值暴露。",
    ),
    "trading": (
        "交易",
        "少换一次仓，能省下多少钱？",
        "持仓缓冲会节省交易费，也会让组合继续持有部分排名下滑的股票。两种变化共同决定最后的收益。",
    ),
    "tables": (
        "数据",
        "公开数据与复核表",
        "查阅开发期与留出期的 39 张汇总表。可按模型、月份或字段值筛选，下载当前结果。公开数据不含逐股明细。",
    ),
    "code": (
        "代码",
        "从数据处理到统计检验",
        "按研究步骤阅读实际运行的 Python 函数。每段代码都能跳转到对应版本的源文件，底部列出复现顺序和数据条件。",
    ),
}
TABLES = {
    "sample": "逐月样本覆盖",
    "core_folds": "主样本训练边界",
    "extra_folds": "扩展池训练边界",
    "core_summary": "主样本模型汇总",
    "core_monthly": "主样本逐月表现",
    "differences": "四项逐月差",
    "paired": "四项差异与分年结果",
    "inference": "正式排名推断",
    "extra_summary": "因子扩展汇总",
    "extra_monthly": "因子扩展逐月表现",
    "extra_pairs": "同池因子增量",
    "styles": "风格逐月路径",
    "style_summary": "风格对照汇总",
    "style_pairs": "相对 EP 的风格差异",
    "extra_styles": "扩展池风格路径",
    "extra_style_summary": "扩展池风格汇总",
    "extra_style_pairs": "各风格下的因子增量",
    "trades": "交易与留存",
    "costs": "费率和缺失压力",
    "execution_audit": "成交行情核查",
}
SCRIPTS = {
    "design": ["paired", "inference"],
    "sample": ["sample", "core_folds", "extra_folds"],
    "models": ["core_summary", "extra_summary", "differences", "paired", "extra_pairs"],
    "style": ["style_summary", "extra_style_summary", "styles", "extra_styles"],
    "trading": ["costs", "execution_audit"],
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
        "反转与波动",
        "收益矩阵回退两个月，取连续 11 个已结算月份，并用复利乘积核对动量。",
    ),
    (
        "tools/forward/data.py",
        "liquidity",
        "流动性窗口",
        "日行情按日期与股票匹配，要求成交额和换手率同时为正。最后检查有效天数和覆盖率。",
    ),
    (
        "tools/forward/data.py",
        "standardize",
        "逐月预处理",
        "每列按当月截面处理。EP 已经缩尾，其余先裁剪至 1% 和 99% 分位。",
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
        "排序学习标签",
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
    hashes = json.loads((FORWARD / "freeze.json").read_text())["inputs"]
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
    schema = json.loads((HERE / "schema.json").read_text())
    result = {}
    for period in ["holdout", "development"]:
        result[period] = {}
        for name in TABLES:
            if name == "inference" and period == "development":
                continue
            with (FORWARD / period / (name + ".csv")).open(encoding="utf8") as f:
                head, *rows = csv.reader(f)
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
    body = (HERE / "pages" / (key + ".html")).read_text()
    script = (HERE / "pages" / (key + ".js")).read_text()
    css = (HERE / "style.css").read_text() + (HERE / "reader.css").read_text()
    shared = (HERE / "reader.js").read_text()
    if key == "style":
        shared += "\n" + (HERE / "plot.js").read_text()
        body = body.replace("{{PLOT}}", (HERE / "plot.html").read_text())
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
