# 017　2026-12-28 016 诊断的跨期稳定性与不确定性复核

本项在看过 016 公开报告后提出，登记为**事后复核**，不是预注册确认性检验。不重训、不调参、不修改 `output/report/forward/freeze.json` 及冻结预测；只读取已发布的公开汇总表。保留 016 的主线收口和原表，不新增正式多重检验假设。

## 复核问题

- 016 的 D3 非线性机制在开发期（2020–2022）是否同向：特征五分组的实际收益峰值、最高分位回落和 RF3 相对 R3 的极端组持仓差。
- 016 的市值加权（VW）RF3−R3 月净收益差，以及三因子 Alpha 在 36 个月样本下的不确定性；不把“不显著”写成“为零”。

## 输入与口径

- **机制稳定性**：读取 `output/report/forward/diagnostics/mechanism_1d.csv`，按 `feature × quintile` 对齐开发期与留出期。报告峰值分位、Q5 相对峰值的收益差、RF3−R3 的 top20 持有占比差，以及两期五分位收益的 Spearman 秩相关（仅 5 点描述统计）。不新增股票层数据。
- **权重收益差**：读取 `diagnostics/weighting_monthly.csv` 中 `bps=10`、`assumption=median` 的普通持仓路径，EW 与 VW 各 36 个月。统计口径与 `Code.forward_eval.paired` 一致：连续 6 月块、不循环、2,000 次、seed 42，输出 `mean / wins / tied / without_best / low / high`。EW 行须与冻结的 `paired.csv` 中 `P3_sim` 交叉核对。
- **Alpha 区间**：读取 `diagnostics/alpha_regression.csv` 中 `period=holdout`、`bps=10`、`factor_set=VW`、`spec=three_factor` 的行。沿用原表 HAC(4) 标准误：`se_ann = alpha_se × 12`，`CI = alpha_ann ± 1.959964 × se_ann`，`MDE80 = (1.959964 + 0.841621) × se_ann`。均为渐近正态近似，同时保留原表的 `p_norm` 与 `p_t`。全部结果仍为事后描述，不进入正式 Holm 检验。

## 输出

`output/report/forward/diagnostics/` 下四张新表：`mechanism_stability.csv`、`mechanism_stability_summary.csv`、`weighting_pairs.csv`、`alpha_intervals.csv`。生成脚本为 `tools/forward/robustness.py`，测试为 `tests/test_robustness.py`。

## 边界

两期机制表的分组收益来自已使用的 2020–2022 开发期与 2023–2025 留出期，均不能当作新的盲测。五分位收益的 Spearman 相关只是描述性汇总，不用于显著性推断。Alpha 区间依赖原表 HAC(4) 标准误的渐近近似；36 个月下功效有限。人工独立复核仍未完成，不把自动核对写成组员复核。
