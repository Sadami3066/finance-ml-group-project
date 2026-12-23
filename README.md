# 多因子选股的预测能力与投资价值——模型比较、交易成本与换手控制的样本外研究

**手里的数据、时间和交易费用有限，怎么在看见收益之前选一种方法？** 我们在同一批沪深股票上比较单 EP、等权合成、线性模型和随机森林。先检查预测排名，再模拟真正持有排名靠前的股票会怎样。

[打开研究工作台](https://sadami3066.github.io/finance-ml-group-project/) · [当前结果](docs/FINDINGS.md) · [领任务](https://sadami3066.github.io/finance-ml-group-project/#tasks) · [复核模板](records/reviews/README.md)

## 第一次来，从这里开始

1. **想知道研究在做什么**，读[总纲](RESEARCH_PLAN.md)和[实验方法](docs/V2.md)。不熟悉指标可以先看[概念手册](portal/guide.md)。
2. **想参与研究**，从 D04 样本、M04 选模型、P03 费用中任选一项，先查[公开 Issue](https://github.com/Sadami3066/finance-ml-group-project/issues)。[协作规范](CONTRIBUTING.md)说明认领、复核与归档。按任务推进，没有按天排期。
3. **想检查结果**，打开 [V2 表格和运行说明](output/report/v2/README.md)。无需原始股票数据也能执行 `.venv/bin/python tools/check_dev2.py`。做研究操作时用[记录工具](records/README.md)留档。

## 可以说到哪一步

只用了开发期数据，评价 2020–2022 年 36 个信号月。课堂面板中的 EP 已经做过行业和市值调整。年报历史版本与部分退出待核。交易结果是假设都能买卖的模拟。2023–2025 年信号继续封存。

- [V1 研究解读](docs/PILOT.md)和[离线交互报告](output/presentation/v1/validation.html)保留历史口径。V2 每次都用以前的成绩选参数。不要把两个版本的数值混用。
- [版本目录](output/README.md)保留报告和展示两条线。当前只做研究。查阅[小组作业要求](docs/REQUIREMENTS.md)和[数据来源与核对](docs/DATA_SOURCES.md)。
- [V2 早期提案](docs/archive/V2-proposal.md)存放未实施的候选方法。正式实验配置仍关闭。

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
5. [配置草案](configs/research_spec.yaml)：默认参数的集中记录；启动前填写待核实项并冻结版本。
6. [资料依据](docs/REFERENCES.md)：课程材料、文献与方法来源，以及结论使用边界。

实施时，数值参数以已冻结的配置为准；定义和算法以数据合同、实验协议为准。发现两者冲突应先修订并记录，不能由程序静默决定。冻结前的草案修改属于正常设计；查看测试结果后的改变必须另列为探索性实验。

## 计划中的完整研究主线（受限交易尚未实现）

    EP、ROE、动量
        → 六个得分版本
        → 相同样本上的样本外预测与排序比较
        → 四个主要得分 × 普通/缓冲持仓
        → 模拟受限成交、现金、成本与组合绩效
        → 信息增量、模型增量、净投资价值的结论
