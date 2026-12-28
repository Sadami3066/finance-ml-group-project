# 多因子选股的预测能力与投资价值

**模型比较、交易成本与换手控制的样本外研究**

[交互展示](https://sadami3066.github.io/finance-ml-group-project/) · [研究设计](https://sadami3066.github.io/finance-ml-group-project/design.html) · [数据](https://sadami3066.github.io/finance-ml-group-project/tables.html) · [代码](https://sadami3066.github.io/finance-ml-group-project/code.html) · [完整研究结果](output/report/forward/README.md) · [复算说明](records/operations/forward.md)

在沪深 A 股上，机器学习能否比简单因子排得更准？把排名变成持仓后，收益有多少来自市值配置？

## 2023–2025 年样本外结果

36 个信号月，100,427 个股票月。按月选前 20%，等权持有，买卖各计 0.1%。下表为普通持仓的理想成交模拟。

| 方法 | 月均 Rank IC | 扣费年化 | 月均双边换手 | 最大回撤 |
|---|---:|---:|---:|---:|
| 单 EP | 0.0503 | 15.62% | 28.73% | −18.00% |
| 三因子 Ridge | 0.0508 | 16.05% | 43.51% | −19.81% |
| 三因子随机森林 | 0.0649 | 19.68% | 60.34% | −18.35% |
| 七因子 LightGBM | 0.0814 | 22.69% | 72.67% | −21.43% |
| 全池等权持有 | — | 14.69% | 12.18% | −21.76% |

- **预测**　同样使用 EP、ROE、动量，随机森林比岭回归的月均 Rank IC 高 0.01407，Holm 校正后 p = 0.0199。
- **市值**　每个市值组分别选股，七因子 LightGBM 和单 EP 的净年化分别为 15.61% 和 16.07%。统一排名下的优势消失。
- **新增信息**　在四项新增信息完整的 100,385 条股票月上，LightGBM 从七因子扩至十一因子，月均 Rank IC 从 0.0825 升到 0.0995。主要改善来自流动性信息。
- **交易**　三因子森林应用缓冲后换手减少，月均模拟净收益却少了 2.66 个基点。

留出期已使用。课堂曾展示后期 EP 表现。财报版本、交易限制和退出结算未完全核实，交易收益仅作模拟。详见[排名检验](output/report/forward/holdout/inference.csv)和[成交核对](output/report/forward/holdout/execution_audit.csv)。

## 复核与维护

| 目的 | 材料 |
|---|---|
| 核对数字 | [样本外表格](output/report/forward/holdout/) · [开发期对照](output/report/forward/development/) |
| 理解方法 | [研究总纲](docs/README.md) · [实验登记](records/decisions/015-forward.md) · [文献](docs/REFERENCES.md) |
| 复现研究 | [基础环境](Code/README.md) · [样本外流程](records/operations/forward.md) · [测试](tests/) |
| 团队协作 | [任务表](docs/TASKS.md) · [协作规范](CONTRIBUTING.md) · [课程要求](docs/REQUIREMENTS.md) · [历史](records/HISTORY.md) |
| 维护展示 | [展示站构建](portal/README.md) · [公开汇总](output/README.md) |

在根目录运行 `python3 tools/check.py` 核对文档和汇总。原始行情、逐股记录、完整日志和个人材料保留在本地。
