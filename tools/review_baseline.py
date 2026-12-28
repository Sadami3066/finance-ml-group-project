"""Build a review sheet from public aggregates. No fitting or security-level access."""

import argparse
import csv
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "output/tables"
OUT = ROOT / "output/REVIEW.md"


def read(name):
    with (BASE / f"{name}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def render():
    ic = read("monthly_ic")
    folds = read("folds")
    paths = read("portfolios")
    if [r["ym"] for r in ic] != [
        f"{y}{m:02d}" for y in (2020, 2021, 2022) for m in range(1, 13)
    ]:
        raise ValueError("Unexpected signal months")
    lines = [
        "# 逐年选参 · 开发基线复核表",
        "",
        "只读取 [dev2main01 汇总](tables/)。计算脚本为 tools/review_baseline.py。开发样本已被查看，所有交易结果均假设理想成交。以下属于 B1 和 T1 的初步核对，不能替代扩展实验或正式检验。",
        "",
        "## 排名能否延续到下一年？",
        "",
        "森林每年使用内层排序成绩选参数。训练列为样本内拟合，内层列为所选参数的历史逐年预测，外层列为该年 12 个月平均 Rank IC。三列评价区间不同，落差可能同时包含过拟合、选择偏差和时期变化。",
        "",
        "| 信号年 | 最后训练标签到期日 | 内层月数 | 训练 | 内层 | 外层 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for f in folds:
        if not f["forest"]:
            continue
        outer = mean(float(r["RF3"]) for r in ic if r["ym"].startswith(f["year"]))
        lines.append(
            f"| {f['year']} | {f['last_exit']} | {f['inner']} | {float(f['train_rf']):.4f} | {float(f['inner_rf']):.4f} | {outer:.4f} |"
        )
    lines += [
        "",
        "## 排名、持仓与成本",
        "",
        "有符号月均 Rank IC 除以月度样本标准差得到 ICIR。正值月份按严格大于零计数。组合均买前 20%，每侧 10 bp，缺失收益采用当月可观测收益中位数。主动差为策略年化减同池等权年化，单位为百分点。",
        "",
        "| 得分 | 平均 IC | ICIR | 正值月数 | 免成本年化 | 扣费年化 | 主动差 | 月均双边换手 | 最大回撤 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    def get(key, policy="standard", fee="10"):
        (row,) = [
            p
            for p in paths
            if p["score"] == key
            and p["policy"] == policy
            and p["bps"] == fee
            and p["assumption"] == "median"
        ]
        return {k: float(row[k]) for k in ("cagr", "monthly_turnover", "max_drawdown")}

    benchmark = get("POOL_EW")["cagr"]
    for key in ("EP", "EQ3", "RIDGE3", "RF3"):
        vals = [float(r[key]) for r in ic]
        path = get(key)
        net = path["cagr"]
        lines.append(
            f"| {key} | {mean(vals):.4f} | {mean(vals) / stdev(vals):.3f} | {sum(x > 0 for x in vals)}/36 | {get(key, fee='0')['cagr']:.2%} | {net:.2%} | {(net - benchmark) * 100:+.2f} | {path['monthly_turnover']:.2%} | {path['max_drawdown']:.2%} |"
        )
    lines += [
        "",
        f"同池等权扣费年化为 {benchmark:.2%}。整池 Rank IC 与前 20% 持仓覆盖不同，仍需核对五组收益、头部命中和风险暴露。",
        "",
        "## 缓冲的改善有多少来自持仓变化？",
        "",
        "同一得分下，以缓冲减普通持仓。毛差取零费率年化之差。费用拖累变化取净差减毛差，含复利和费用引起的仓位变化，不等于逐笔手续费之和。最后一列为 10 bp 路径的月均双边换手差。各列均为百分点。",
        "",
        "| 得分 | 毛差 | 费用拖累改善 | 净差 | 换手差 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key in ("EP", "EQ3", "RIDGE3", "RF3"):
        gross = get(key, "buffer", "0")["cagr"] - get(key, fee="0")["cagr"]
        net = get(key, "buffer")["cagr"] - get(key)["cagr"]
        turn = get(key, "buffer")["monthly_turnover"] - get(key)["monthly_turnover"]
        lines.append(
            f"| {key} | {gross * 100:+.3f} | {(net - gross) * 100:+.3f} | {net * 100:+.3f} | {turn * 100:+.2f} |"
        )
    lines += [
        "",
        "上表为年化描述，P3、P4 按逐月净收益差检验。费用差、排名持续性与持仓留存要分别核对。",
        "",
        "本页数字来自 `dev2main01` 原开发基线（ROE 含 24 行事后更正）。使用还原原值的对照复算见[模型扩展与过拟合诊断](report/models/README.md)，同名数字略有差异（如 RF3 扣费年化 16.33%）。",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    if parser.parse_args().write:
        OUT.write_text(render(), encoding="utf-8")
    if OUT.read_text(encoding="utf-8") != render():
        raise ValueError("Baseline review drift")
    print("Baseline review matches dev2main01.")
