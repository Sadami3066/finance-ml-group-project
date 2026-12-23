# 多因子选股的预测能力与投资价值——模型比较、交易成本与换手控制的样本外研究

**增加因子和使用机器学习，能否提高选股预测能力？这种改善能否在扣除交易成本后保留下来？** 我们在同一批沪深股票上比较打分方法，再检验换手控制对净收益的影响。

[研究工作台](https://sadami3066.github.io/finance-ml-group-project/) · [研究总纲](RESEARCH_PLAN.md) · [V2 完整计划](docs/V2.md) · [任务认领](research/README.md) · [当前证据](output/report/v2/EVIDENCE.md)

## 现在做到哪里

**V2 正在开发。** 已有同一股票池上的三因子逐年验证和理想成交模拟。每侧 10 bp 的中位数情景下，森林相对三因子 Ridge 的月均 Rank IC 高 0.0183，模拟月净收益平均高 0.225 个百分点，但净收益差的描述区间跨零。两者都要与单 EP 和同池基准一起看。[结果解读](docs/FINDINGS.md) · [基线复核表](output/report/v2/BASELINE.md)

研究接下来要解释排名改善能否出现在高分持仓里，换股时损失多少，风险暴露能解释多少。原定 P1–P4 为主要检验。V2 还包括独立数据核查、因子扩展、LightGBM、LambdaMART、风险归因、成本优化和交易频率对照。见[为什么这样安排](records/decisions/004-v2-scope.md)。

2020–2022 年已用于开发。课堂数据用途、历史财报版本和 125 条缺失收益仍待核。2023–2025 年信号封存。按任务推进，暂缓展示人员安排、PPT 和论文定稿。

## 从哪里开始

| 想做什么 | 入口 |
| --- | --- |
| 看懂研究 | [概念手册](portal/guide.md)、[最初计划](docs/archive/RESEARCH_PLAN_v0.1.md)、[V1 解读](docs/PILOT.md)、[离线报告](output/presentation/v1/validation.html) |
| 领任务 | [看板](https://sadami3066.github.io/finance-ml-group-project/#tasks/ready)、[公开 Issue](https://github.com/Sadami3066/finance-ml-group-project/issues)、[协作规范](CONTRIBUTING.md)、[独立复核模板](records/reviews/README.md) |
| 做实验 | [数据核验](docs/DATA_SOURCES.md)、[登记模板](research/EXPERIMENT.md)、[操作留档](records/README.md)、[V2 运行命令](output/report/v2/README.md) |
| 对照老师要求 | [小组项目验收](docs/REQUIREMENTS.md)、[报告和展示两条线](output/README.md)、[关键会话索引](records/ai/INDEX.md) |

第一次参与可选 D05、M05 或 P03，从汇总表独立复核样本、预测或交易。继续深入时按任务依赖交接，不能替他人填写审阅结果。仓库、Issue 和 Pages 均公开。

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
