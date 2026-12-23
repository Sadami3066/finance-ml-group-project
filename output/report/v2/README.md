# V2 研究材料 · 开发基线待复核

先看[证据索引](EVIDENCE.md)、[训练落差与成本分解](BASELINE.md)和[任务状态](../../../research/README.md)。以下命令复现当前已实现的基线。八组实验的完整安排见[V2 计划](../../../docs/V2.md)。

**问题**　增加因子与改变模型能否改善选股排序？按同一规则买入后，扣费和控制换手对投资表现有何影响？

查看[结果解读](../../../docs/FINDINGS.md)、[比较方法](../../../docs/V2.md)和[独立复核任务](../../../records/reviews/README.md)。[报告结构](PLAN.md)留待定稿阶段。

## 开发基线证据

dev2main01 复用 dev2fit01 的共同池预测。六张表已逐项核对，保留原运行中的相同数值。组合收益和换手均以小数存储，0.01 表示 1%。Rank IC 是名次相关系数，没有收益单位。

| 问题 | 证据 |
| --- | --- |
| 各模型怎样防止用到未来收益 | [拟合日期](runs/dev2main01/folds.csv)和[各组参数的逐月成绩](runs/dev2main01/candidate_ic.csv) |
| P1、P2 的排序差 | [逐月 Rank IC、股票数量和有效收益数](runs/dev2main01/monthly_ic.csv) |
| P3、P4 的净收益差与换手 | [10 bp 逐月交易](runs/dev2main01/trades_base.csv)及[五档费用与三种缺失情景](runs/dev2main01/portfolios.csv) |
| 四项比较的均值、胜出月份、重抽样区间 | [P1–P4 配对结果](runs/dev2main01/paired.csv) |

从六张汇总表生成复核表可执行 `python3 tools/review_baseline.py --write`，去掉 --write 只做一致性检查。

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
```

记录见[主线恢复](../../../records/decisions/003-primary-scope.md)和[复核过程](../../../records/operations/scope.md)。开发区不支持完整受限交易结论，历史公告修订及 125 个缺失标签未解决，正式检验保持关闭。
