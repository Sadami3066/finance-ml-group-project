# 018　2026-12-28 结论稳健性审计：P2 时间稳定性、Alpha 多重检验与成本衰减

本项在看过 016、017 公开材料后提出，登记为**事后复核**，不是预注册确认性检验。只读取已发布的公开汇总表，不重训、不改参、不改 `output/report/forward/freeze.json` 和任何既有数值；不增加正式检验假设。目的不是推翻原结论，而是明确结论在时间、检验族与费率三个维度上的边界。

## 复核问题

- **P2 时间稳定性**：留出期 P2 的显著表现是否在 2023–2025 三年均匀？剔除 2023 或少数高贡献月份后还剩多少，是否仍显著？
- **Alpha 多重检验**：`alpha_regression.csv` 全表 256 行（每期 128 行），有多少名义显著？按期间做 Benjamini–Hochberg（BH）校正后还剩多少？方向如何？
- **成本衰减**：在 `weighting_costs.csv` 的 0/5/10/20/50 bp 费率网格上，RF3 相对 R3 的年化净收益优势衰减多快？相对于同加权全池呢？

## 口径

- **P2**：读取 `output/report/forward/holdout/differences.csv` 的 P2 月差。HAC(4) 方差沿用 `Code.inference.primary_statistics` 的 Bartlett 核公式；全期行须与冻结 `holdout/inference.csv` 的 P2 行一致。按年（每年 12 个月）的 HAC 只作描述，不当作正式推断；剔除最佳月份是按 P2 月差排序后去掉最大值，属于敏感性检查。
- **Alpha FDR**：读取 `output/report/forward/diagnostics/alpha_regression.csv`。在每一时期内对全部 128 行（8 个 score × EW/VW × 0/10 bp × 两套因子 × 两种设定）分别对 `alpha_p_norm` 和 `alpha_p_t` 做 BH 校正，得到 `q_norm`、`q_t`。EP 与 R1 的数值相同，仍按原表两行计入；不删行、不改变原表。
- **成本**：读取 `diagnostics/weighting_costs.csv` 中 `assumption=median`、留出期、权重 EW/VW 的 0/5/10/20/50 bp 行。比较 RF3 与 R3、POOL 的复合年化净收益差（百分点），并计算 50 bp 时相对 0 bp 的优势保留比例 `(gap_50 / gap_0)`。网格最大只有 50 bp，不做外推，不报告网格外的“盈亏平衡点”。

## 输出

`output/report/forward/robustness/` 下五张表：`p2_time_stability.csv`、`alpha_fdr.csv`、`alpha_fdr_summary.csv`、`cost_decay.csv`、`cost_decay_summary.csv`。生成脚本 `tools/forward/conclusion_audit.py`，测试 `tests/test_conclusion_audit.py`。

## 边界

本项仍是事后诊断，BH 校正只针对本次 alpha 表的 128 行检验族，不把它当作预注册确认性推断。按年的 HAC 与剔除最佳月份的结果都只是敏感性描述。2023–2025 留出期已使用，任何新增检验都不能宣称为新的样本外证据；人工独立复核待做。
