# V2 研究材料 · 等待独立复核

**问题**　只凭当时能得到的信息，能否选到后来排序更准、扣费后也更好的方法？

先看[结果解读](../../../docs/FINDINGS.md)和[怎样比较](../../../docs/V2.md)。再从[三项独立复核](../../../records/reviews/README.md)中任选一项。早期的[报告规划](PLAN.md)只作为归档。当前没有制作论文或 PPT。

## 从哪张表开始

| 想查什么 | 证据 |
| --- | --- |
| 当时能看到什么 | [每年训练和选参截止日](runs/dev2eval01/folds.csv)及[每组候选的历史表现](runs/dev2eval01/candidate_ic.csv) |
| 当时会选谁 | [三次年初决定](runs/dev2eval01/decisions.csv)、[两种规则与固定方法的净值](runs/dev2eval01/choices.csv) |
| 谁排得准 | [分条件、分年和历史状态汇总](runs/dev2eval01/conditions.csv)及[逐月成绩与样本量](runs/dev2eval01/monthly_ic.csv) |
| 差异多大 | [配对月差及重抽样区间](runs/dev2eval01/paired.csv)，P1、P2 是排序差，P3、P4 是假设成交下的月净收益差，其他带 net 的行也用收益单位 |
| 成本与资金 | [540 条模拟路径汇总](runs/dev2eval01/portfolios.csv)、[每只股票的假设预算](runs/dev2eval01/budget.csv) |
| 10 bp 的逐月明细 | [全历史](runs/dev2eval01/trades_base.csv)、[短历史](runs/dev2eval01/trades_short.csv)、[连续入池](runs/dev2eval01/trades_matched.csv)、[延迟](runs/dev2eval01/trades_stale.csv) |
| 事后解释 | [分月因子、风格和收益](runs/dev2post01/diagnostics.csv)。partial 是把名次分别对一级行业和对数市值回归后，得分残差与收益残差的相关。仅作补充诊断 |

数值以小数存储。0.01 的收益率代表 1%，0.01 的 Rank IC 是相关系数。RF1 只给森林 EP，RF3 给它三列。fixed_rf 使用对照组当年选出的参数。prior_end 记录信号前最近已到期的历史信号月。by_ic、by_net 只在全历史组计算。folds 中前两年用于积累预测，尚未选择参数。三组不填选择记录的情景不参与两种选择规则的比较。

## 和 V1 相比变了什么

同一共同池，同一候选网格。逐股核对了 2020–2022 年全部 12 组候选预测，绝对误差不超过 1e−12。V1 用整段开发期选一个设置。V2 每年用当时已结束的预测重选，年度森林参数分别为深度 8、叶节点至少 500 条，深度 5、至少 100 条，深度 5、至少 100 条。

| 全历史普通持仓 | V1 | V2 |
| --- | --- | --- |
| EP 月均 Rank IC | 0.0292 | 0.0292 |
| 森林月均 Rank IC | 0.0195 | 0.0152 |
| 森林 10 bp 年化，中位数情景 | 18.01% | 16.31% |

结果对选参方式敏感。不能把差值直接当成过拟合的精确大小，也不能把已看过的月份算成新盲测。

## 如何重算

用仓库根目录的 Python 3.12 环境。仅检查汇总表执行 `.venv/bin/python tools/check_dev2.py`。完整重跑需要有权取得同版输入，先按仓库 [README](../../../README.md) 准备基线。本轮读取 `runs/baseline/features.parquet` 和 `runs/baseline/candidates.parquet`，首次在新环境构建时以 baseline 为运行名。已有该目录时先校验，禁止覆盖。若输入指纹和 [登记配置](../../../configs/dev2.yaml) 不同，先定位版本差异。

以下是新运行号的示例，每次更换编号。运行产物保留在本地。拷贝进入版本目录前只选可公开的汇总表。

```bash
py=.venv/bin/python
"$py" tools/record.py --id verify02 --purpose 核验基线 --input runs/baseline/evaluation/checksums.json -- "$py" -m Code.verify baseline
"$py" tools/record.py --id fit02 --purpose 逐年选择参数 --input Code --input configs --input requirements.txt --input runs/baseline/features.parquet --input runs/baseline/candidates.parquet --output runs/dev2fit02 -- "$py" -m Code.dev2_fit dev2fit02 --workers 14
"$py" tools/record.py --id eval02 --purpose 判断排序和净收益 --input Code --input configs --input runs/dev2fit02 --input runs/baseline/features.parquet --output runs/dev2eval02 -- "$py" -m Code.dev2_eval dev2fit02 dev2eval02
"$py" tools/record.py --id check02 --purpose 复算汇总 --input tools/check_dev2.py --input runs/dev2eval02/aggregate -- "$py" tools/check_dev2.py runs/dev2eval02/aggregate
"$py" tools/record.py --id post02 --purpose 事后核对 --input Code --input runs/baseline/features.parquet --input runs/dev2fit02 --input runs/dev2eval02/aggregate --output runs/dev2post02 -- "$py" -m Code.dev2_explain runs/dev2fit02 runs/dev2eval02 runs/dev2post02
```

本次记录见[过程日志](../../../records/operations/dev2.md)。开发区不支持完整受限交易结论，历史公告修订及 125 个缺失标签未解决，正式检验保持关闭。
