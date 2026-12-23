# 多因子选股、模型比较与交易成本研究

研究题目：**多因子选股的预测能力与投资价值——模型比较、交易成本与换手控制的样本外研究**。

[**打开研究工作台**](https://sadami3066.github.io/finance-ml-group-project/) · [任务看板](https://sadami3066.github.io/finance-ml-group-project/#tasks) · [协作规范](CONTRIBUTING.md) · [V2 方法改进计划](docs/V2.md)

协作页公开，仓库与组内 Issue 保持私有。正式题目沿用原文，V2 仅登记方法候选，尚未启动。看板通过修改 `portal/tasks.json` 并合并 PR 更新，个人核读状态仅保存在浏览器。

**2026-12-23 已完成第一版历史验证。** [离线交互报告](output/presentation/v1/validation.html)可用浏览器打开，切换模型、交易费率与缺失收益假设。[研究解读与分工](docs/PILOT.md)说明主要发现、证据边界和组员交接。

- 验证期为 2020–2022 年 36 个信号月。测试期 2023–2025 年未参与本组拟合、选参和绩效计算。
- 老师提供沪深北课堂面板，本组取沪深记录，补充东方财富年度加权 ROE，使用连续复权开盘收益构造动量。最早有效信号月为 2016 年 1 月。
- 目前只做探索性比较。财务修订、退市结算和受限成交尚待核查。下列 v0.1 计划描述正式研究目标，开发实现中的差异见 [PILOT](docs/PILOT.md)。没有解锁正式测试，配置里的 run_enabled 仍为 false。

## 交付与复核入口

先读[研究总纲与展示倒排](RESEARCH_PLAN.md)、[小组要求逐项核对](docs/REQUIREMENTS.md)、[独立数据路线](docs/DATA_SOURCES.md)和[复现记录说明](records/README.md)。课堂报告按一周后暂排，正式时间以通知为准。

| 用途 | V1 | V2 | 最终制作 |
| --- | --- | --- | --- |
| 课堂展示 | [时间分配与问答](output/presentation/v1/README.md) | [图表审阅](output/presentation/v2/README.md) | output/presentation/final |
| 研究报告 | [证据与索引](output/report/v1/README.md) | [章节与验收](output/report/v2/README.md) | output/report/final |

[交付目录与组装清单](output/README.md)说明报告与附件的提交方式。V1 原 results 文件已按用途迁入两条线，保持原始哈希。原始资料、逐股数据、运行目录、终稿和提交包只在受控环境留存。组内任务注意保留真实 AI 会话和人工判断，互评只交助教。

## 本地复现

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
