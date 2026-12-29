# 多因子选股的预测能力与投资价值

**模型比较、交易成本与风格约束的样本外研究**

[交互展示](https://sadami3066.github.io/finance-ml-group-project/) · [研究设计](https://sadami3066.github.io/finance-ml-group-project/design.html) · [数据](https://sadami3066.github.io/finance-ml-group-project/tables.html) · [代码](https://sadami3066.github.io/finance-ml-group-project/code.html) · [完整研究结果](output/report/forward/README.md) · [事后金融诊断](output/report/forward/diagnostics/README.md) · [结论稳健性审计](output/report/forward/robustness/README.md)

在沪深 A 股上，机器学习相对简单 EP 基准的增量究竟来自哪里？是真实的非线性选股能力，还是小盘风格暴露与换手幻觉？

## 2023–2025 年样本外结果（三因子主检验 + 七因子扩展）

36 个信号月，100,427 个股票月。全部主线特征仅来自课堂面板与东方财富已公告年报。按月选前 20%，买卖各计 0.1%，下表同时列出普通等权（EW）与市值加权（VW）的理想成交模拟；其中扣费年化、换手与最大回撤为等权口径，市值加权口径的最大回撤见[事后诊断](output/report/forward/diagnostics/README.md)。

| 方法 | 月均 Rank IC | 等权扣费年化 | 月均双边换手 | 等权最大回撤 | 市值加权净年化 | 三因子 VW Alpha |
|---|---:|---:|---:|---:|---:|---:|
| 单 EP | 0.0503 | 15.62% | 28.73% | −18.00% | 14.18% | −0.19% |
| 三因子 Ridge | 0.0508 | 16.05% | 43.51% | −19.81% | 15.99% | +0.98% |
| 三因子随机森林 | 0.0649 | 19.68% | 60.34% | −18.35% | 17.78% | +2.86% |
| 七因子 Ridge | 0.0790 | 18.43% | 87.08% | −18.20% | 13.47% | −3.10% |
| 七因子随机森林 | 0.0851 | 24.82% | 58.52% | −22.04% | 20.91% | −0.45% |
| 七因子 LightGBM | 0.0814 | 22.69% | 72.67% | −21.43% | 7.39% | −6.69% |
| 全池等权持有 | — | 14.69% | 12.18% | −21.76% | 10.91% | — |

> 主检验按逐月配对推断：P1、P2 用四阶 HAC 与 Holm 校正；P3、P4 仅报告理想成交模拟，6 月块重抽区间跨零。**交易收益仅为模拟，不是可实现的实盘收益**；留出期已使用，不能再次当作盲测。

- **主检验（P1–P2）**　相同三因子（EP、ROE、动量）下，随机森林（RF3）比岭回归（R3）月均 Rank IC 高 0.01407（25/36 月胜出，Holm 校正 $p = 0.0199$），且在市值分组、剔除小盘和得分中性化后全部稳健为正。
- **机制（为什么 RF3 赢 R3）**　留出期动量呈倒 U 型（中段 Q3 收益最高、过热 Q5 回落）、EP 在 Q5 出现边际递减；线性岭回归被迫给 Q5 最高分，随机森林将高动量 Q5 持仓砍半（36.0% → 18.8%）并实现五分组严格单调（$\rho = 1.00$）。017 稳健性复核提示：动量 Q5 的减持在开发期未复现，VW 收益差与 Alpha 的区间仍跨零，见[事后诊断](output/report/forward/diagnostics/README.md)第五节。
- **风格与容量卸妆（七因子扩展）**　七因子 LightGBM（GB7）等权净年化达 22.69%，但 65.9% 押在最小市值五分组：一旦改为市值五分组内选股，年化跌回 15.61%（低于单 EP 的 16.07%）；改为市值加权后更崩至 7.39%（跑输市值加权全池 10.91%）。扣除面板内市场、小盘与价值三因子后，GB7 与 RF7 的年化 Alpha 均不显著（EW 分别为 +0.26% 与 +1.69%，VW 为 −6.69% 与 −0.45%），且 2024 年 1 月微盘冲击中单月暴跌逾 21%。
- **交易（P3–P4）**　三因子森林相对岭回归的月均净收益差（+25.54 bp）区间仍跨零；应用前 30% 旧仓缓冲后双边换手从 60.34% 降至 33.26%，但月均模拟净收益略降 2.66 bp。

按 [016 收口决定](records/decisions/016-refocus.md)，原 `015` 中的十一因子外部日线扩展与 LambdaMART 排序目标已降级归档留存，不再列入主线。留出期已使用，课堂曾展示后期 EP 表现；财报原始版本、交易限制与退出结算未完全核实，交易收益仅作模拟。详见[排名检验](output/report/forward/holdout/inference.csv)、[成交核对](output/report/forward/holdout/execution_audit.csv)与[事后诊断](output/report/forward/diagnostics/README.md)。

## 复核与维护

| 目的 | 材料 |
|---|---|
| 核对数字 | [样本外主表](output/report/forward/holdout/) · [事后诊断表](output/report/forward/diagnostics/) · [开发期对照](output/report/forward/development/) |
| 理解方法 | [研究总纲](docs/README.md) · [016 收口方案](records/decisions/016-refocus.md) · [015 冻结登记](records/decisions/015-forward.md) · [文献](docs/REFERENCES.md) |
| 复现研究 | [基础环境](Code/README.md) · [样本外流程](records/operations/forward.md) · [016 诊断复算](records/operations/refocus.md) · [测试](tests/) |
| 团队协作 | [任务表](docs/TASKS.md) · [协作规范](CONTRIBUTING.md) · [课程要求](docs/REQUIREMENTS.md) · [历史](records/HISTORY.md) |
| 维护展示 | [展示站构建](portal/README.md) · [公开汇总](output/README.md) |

在根目录运行 `python3 tools/check.py` 核对文档和汇总。原始行情、逐股记录、完整日志和个人材料保留在本地。
