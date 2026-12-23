# 多因子选股的预测能力与投资价值——模型比较、交易成本与换手控制的样本外研究

[研究工作台](https://sadami3066.github.io/finance-ml-group-project/) · [研究总纲](RESEARCH_PLAN.md) · [V2 完整计划](docs/V2.md) · [任务认领](research/README.md) · [当前证据](output/report/v2/EVIDENCE.md)

<!-- overview:start -->
## 我们想弄清什么？

**多给模型一些信息，或换用更复杂的机器学习模型，能把股票排得更准吗？如果每月只买排名前 20% 的股票，扣完交易费用还能多赚多少？**

假设一个模型把排名靠后的股票排得更准，前 20% 的名单却没变。它的预测指标可以提高，持仓收益却会完全一样。即使选中的股票表现更好，频繁换股也可能抵消收益。我们把**股票池内的排名、实际选中的股票、扣费后的组合表现**分开看，找出差异出现在哪一步。

老师提供的文献 01 *Noisy Financial Machine Learning* 提醒我们保留有经济意义的简单基准。文献 06 *Machine Learning and the Implementable Efficient Frontier* 则引出交易成本对投资价值的影响。我们把这两个问题放到沪深 A 股上一起检验。

## 每个月怎样选股？

1. **用当时可得的信息打分。** EP 衡量盈利相对股价的高低，现用课堂数据中已调整行业和市值影响的 EP 得分。ROE 衡量企业利用股东资本的盈利能力，动量描述股票过去的涨跌。
2. **在同一批股票上比较方法。** 先固定线性模型 Ridge，检查加入 ROE 和动量有没有用。再固定三个因子，把 Ridge 换成能学习非线性关系的随机森林。另看直接按 EP 排名和三因子等权打分的表现。
3. **先看排名，再看持仓。** Rank IC 衡量当月预测排名与下期收益排名的一致程度。每月末打分，下一交易日开盘模拟等权买入前 20%，持有约一个月。再与等权买入池内所有股票的组合比较。
4. **只改换股规则。** 普通组合每月重新选前 20%。缓冲组合允许仍排在前 30% 的旧持仓留下，再按排名补足。比较换手、费用、净收益和最大回撤，判断少换股带来了什么变化。

## 做到了哪里？

**V1 已跑通并归档。V2 已完成第一轮开发验证，仍待独立复核。** 现有开发数据覆盖 2016–2022 年。V2 每年只用此前已知的收益选参数，再看接下来一年的表现。下表汇总 2020–2022 年的 36 个信号月，共 82,228 条股票月记录。

| 方法 | 月均 Rank IC | 扣费年化收益 | 月均双边换手 | 最大回撤 |
| --- | ---: | ---: | ---: | ---: |
| 单 EP | 0.0292 | 18.51% | 30.31% | −13.30% |
| 三因子等权打分 | −0.0108 | 14.09% | 43.80% | −23.49% |
| 三因子 Ridge | −0.0031 | 13.71% | 46.06% | −22.78% |
| 三因子随机森林 | 0.0152 | 16.31% | 76.13% | −27.45% |
| 随机森林加缓冲 | 0.0152 | 17.01% | 49.95% | −27.30% |
| 全池等权持有 | — | 17.28% | 13.57% | −23.36% |

模拟假设买卖每侧收费 0.1%，目标交易都能成交，缺失收益以当月股票池可观测收益的中位数代替。全池等权无需打分。缓冲只改持仓，沿用原随机森林的预测排名。

## 现在能看出什么？

- **增加因子。** 单 EP 的 Ridge 月均 Rank IC 为 0.0292，恰好与直接按 EP 排名相同。加上 ROE 和动量后降到 −0.0031。这个结果只适用于当前样本和这套线性模型。
- **更换模型。** 三因子随机森林在 36 个月中有 23 个月排得比三因子 Ridge 更准，月均 Rank IC 提高 0.0183，仍低于单 EP。
- **买入高分股票。** 森林比 Ridge 的月净收益平均高 0.225 个百分点，但换手更多、回撤更深。森林的扣费年化收益也低于全池等权的 17.28%。
- **减少换股。** 加入缓冲后，森林的月均双边换手下降 26.18 个百分点，扣费年化收益提高约 0.70 个百分点。即使免手续费，年化收益也提高约 0.34 个百分点。留下哪些股票同样值得研究。

**还不能断言哪种方法能持续胜出。** 森林相对 Ridge、缓冲相对普通持仓的月净收益差，重抽样得到的 95% 区间都包含零。历史财报修订、缺失收益和实际能否成交也会影响判断。

[逐项看结果](https://sadami3066.github.io/finance-ml-group-project/#findings) · [核对计算和分年表现](https://sadami3066.github.io/finance-ml-group-project/#baseline) · [在首页调整费用和缺失假设](https://sadami3066.github.io/finance-ml-group-project/#home)

## V2 接下来做什么？

四项主检验分别回答增加信息、更换模型、扣费收益和控制换手的问题。下面八组实验用于复核和解释结果，新增方法单独报告。

| 实验 | 要弄清的问题 | 进展 |
| --- | --- | --- |
| B0 · 复现 V1 | 换一个人能否算出相同的得分和交易结果？ | 已核文件，待逐股复核 |
| B1 · 逐年验证 | 模型在历史上学到的关系，到了下一年还有效吗？ | 已跑基线，待复算 |
| F1 · 新增因子 | 波动率、短期反转和流动性有多少额外信息？ | 待补日行情 |
| F2 · 行业与规模 | 控制行业和市值后，优势还剩多少？ | 待核历史数据 |
| M1 · LightGBM | 同样三个因子，梯度提升树能否改进预测？ | 待实施 |
| M2 · LambdaMART | 直接学习排名，能否更好地选出前 20%？ | 待完成 M1 |
| T1 · 换手控制 | 少交的费用和改变的持仓各贡献多少？ | 已有模拟，待核交易明细 |
| T2 · 组合与交易 | 在组合中考虑成本、改变执行安排或调仓频率，分别有什么影响？ | 待分项验证 |

先核实课堂数据用途，用独立行情交叉检查，追踪财报修订和 125 条缺失收益。再把通过核验的数据用于扩展实验，检查过拟合和风险暴露。**2023–2025 年正式测试仍封存**，待方案、代码和数据冻结并确认后再检验。

## 三个人可以怎样开始？

| 方向 | 先独立复核 | 再深入研究 |
| --- | --- | --- |
| 数据与因子 | [D05 核对股票池和缺失数](https://sadami3066.github.io/finance-ml-group-project/#tasks/D05) | 独立行情、财报公告、新因子 |
| 模型与预测 | [M05 复算排名改善](https://sadami3066.github.io/finance-ml-group-project/#tasks/M05) | 过拟合、提升树与排序模型 |
| 组合与交易 | [P03 复算收益和换手](https://sadami3066.github.io/finance-ml-group-project/#tasks/P03) | 交易账本、成本优化与调仓频率 |

从[任务看板](https://sadami3066.github.io/finance-ml-group-project/#tasks/ready)查看依赖和验收要求，先查同编号 Issue 再认领。每次保留输入、处理步骤、结果和局限，交给另一位组员复核。当前先做研究，各版本分别保存报告和展示的复核材料，正式论文和 PPT 留到最后制作。
<!-- overview:end -->

[完整结果与实验依据](output/report/v2/README.md) · [为什么这样安排 V2](records/decisions/004-v2-scope.md) · [文献与资料](docs/REFERENCES.md)

## 从哪里开始

| 想做什么 | 入口 |
| --- | --- |
| 看懂研究 | [概念手册](portal/guide.md)、[最初计划](docs/archive/RESEARCH_PLAN_v0.1.md)、[V1 解读](docs/PILOT.md)、[离线报告](output/presentation/v1/validation.html) |
| 领任务 | [看板](https://sadami3066.github.io/finance-ml-group-project/#tasks/ready)、[公开 Issue](https://github.com/Sadami3066/finance-ml-group-project/issues)、[协作规范](CONTRIBUTING.md)、[独立复核模板](records/reviews/README.md) |
| 做实验 | [数据核验](docs/DATA_SOURCES.md)、[登记模板](research/EXPERIMENT.md)、[操作留档](records/README.md)、[V2 运行命令](output/report/v2/README.md) |
| 对照老师要求 | [小组项目验收](docs/REQUIREMENTS.md)、[报告和展示两条线](output/README.md)、[关键会话索引](records/ai/INDEX.md) |

仓库、Issue 和 Pages 均公开。请勿上传逐股数据或个人信息，审阅结果由实际复核人填写。

## 仓库如何分工

- **研究**　research 管任务和实验登记，docs 管方法和证据标准，Code、configs、tests、tools 存程序、配置、测试和核验工具。investigations 存来源调查。逐股输入与运行明细本地保存在 data、runs。
- **过程**　records 保留来源、决策、操作、AI 以及复核记录。受限日志留在 .private。
- **版本与提交**　output/report 和 output/presentation 分版复核，正式制作只在各自 final。portal 从登记表和审核过的汇总构建工作台。

不需要原始数据即可执行 `python3 research/registry.py`、`python3 tools/review_baseline.py` 和 `python3 tools/check_delivery.py`。装好研究依赖后再执行 `.venv/bin/python tools/check_dev2.py`。正式的复核操作用记录工具包装。

## 本地复现 V1 输入

以下列出底层命令。实际每步使用 [记录工具](records/README.md) 包装执行，记录唯一操作编号、目的、输入、输出和复核。工程目录可用 `python tools/check_delivery.py` 离线检查。

在项目根目录运行。参考环境为 Python 3.12.14。已有 .venv 和 data/raw 时可直接从单元测试开始。首次运行需要老师提供的 ML3、ML4 或 ML5 课堂数据压缩包，亦可直接传入 ep_ml_panel.parquet。替换命令里的文件路径。

```bash
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python -m Code.sources --panel "/path/to/ML3-K近邻与决策树-课堂数据.zip" --annual
.venv/bin/python -m pytest -q
.venv/bin/python -m Code.train replay01 --workers 6
.venv/bin/python -m Code.evaluate replay01
.venv/bin/python -m Code.report replay01 runs/replay01/report.html
```

训练和评估均使用本地缓存。每次重跑将 replay01 换成未用过的名称，不覆盖原结果。最后一步在生成 HTML 前执行核查，也可单独执行 `python -m Code.verify replay01`。不要使用 Python 的 -O 优化选项。首次下载年报后保留每页响应及元数据。供应商日后可能修订数据，新下载版本应与 output/report/v1/evidence/input_sha256.csv 对照。共享时只提供允许分发的内容。

## 从哪些文件开始

| 模块 | 入口 | 产物 |
|---|---|---|
| 数据 | Code/sources.py 和 Code/panel.py | 原始文件及校验、development.parquet、features.parquet、coverage.csv |
| 选股 | Code/train.py 和 Code/models.py | 年度拟合记录、候选得分、选择结果、scores.parquet |
| 组合 | Code/portfolio.py | 理想目标、交易、净值及成本网格 |
| 验证 | Code/evaluate.py、Code/verify.py、Code/report.py | 分月 IC、预测误差、分组收益、缺失清单和离线报告 |

本机本轮目录为 `runs/baseline/`。逐股结果及原始输入仅保存在本机，Git 只保留代码、方案和汇总结果。缺失收益逐股清单见 `runs/baseline/evaluation/missing_labels.csv`，其中组合列仅列出受影响的选股策略，POOL_EW_only 表示仅涉及同池等权基准。未调查前不推断缺失原因。

## 开发记录

- 既有[可得性调查](investigations/data-feasibility-2026-11-18/README.md)提供候选数据路线。本次找到老师另发的 ML3 面板，更新了原有数据判断。
- dev01 试跑暴露了权重归一化后森林只抽取一行和候选列索引类型错误。已改为显式指定抽取行数及列表索引，新增实际抽样量检查。该轮没有产出有效模型结果。
- dev02 和 dev03 对同一份本地原始快照重新训练，逐股得分和核心汇总完全一致。baseline 补充逐股缺失清单和代码、数据完整性检查。
- 方法与代码由 AI 辅助开发和复算。组员尚需独立验证，实际分工、审阅、课程提交及 AI 对话记录另行留存。当前没有代填人员贡献或互评。

## 正式研究的计划文档

1. [研究总计划](RESEARCH_PLAN.md)：研究问题、范围、实验逻辑、任务分解、报告与交付。
2. [数据合同](docs/DATA_CONTRACT.md)：输入字段、信息可用时点、特征与收益标签、来源核验。
3. [实验与回测协议](docs/EXPERIMENT_PROTOCOL.md)：训练、选参、统计、持仓、成本与缓冲规则。
4. [执行与验收清单](docs/EXECUTION_CHECKLIST.md)：从数据调查到独立复跑的阶段检查。
5. [正式配置草案](configs/research_spec.yaml)用于冻结前核对。[开发配置](configs/dev2.yaml)只控制已实现的基线。
6. [资料依据](docs/REFERENCES.md)：课程材料、文献与方法来源，以及结论使用边界。

实施时，数值参数以已冻结的配置为准；定义和算法以数据合同、实验协议为准。发现两者冲突应先修订并记录，不能由程序静默决定。冻结前的草案修改属于正常设计；查看测试结果后的改变必须另列为探索性实验。
