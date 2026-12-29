# 报告与展示共用的表图证据

本表沿用最初协议的表图编号，描述能用哪些材料复核。开发表不代替正式结果，下面的图号仅用于标识所需证据。没有生成最终论文或演示文件。

[016 事后金融诊断（EW/VW、三因子 Alpha、P2 黑箱与衰减）](report/forward/diagnostics/README.md) · [017 事后稳健性登记](../records/decisions/017-robustness.md) · [018 结论稳健性审计](report/forward/robustness/README.md) · [T03–T08 开发期诊断](report/diagnosis/README.md) · [正式预审及证据限制](../docs/PREFLIGHT.md)

| 报告表 / 关联图 | 现有依据 | 下一项核对 |
| --- | --- | --- |
| T01 来源与漏斗 / 图 F01 | [独立抽查](../docs/DATA_SOURCES.md)、[逐月样本](sample.csv)、[持仓缺口](../records/reviews/D05/README.md) | D06 已确认课堂数据使用与提交规则。D05 和 [D02 停牌核查](report/gaps/README.md)待复核。D03 已核查 30 只历史样本，待补全量覆盖和复权原始依据 |
| T02 特征与样本 | [字段合同](../docs/DATA_CONTRACT.md) | D01 [年报版本、重训和行情复核](report/provenance/README.md)待独立复核，F01 留特征分布、缩尾和样本变化 |
| T03 选参与拟合 | [年度折](tables/folds.csv)、[候选](tables/candidate_ic.csv) | [修正样本的 M02、M06、M03](report/models/README.md)已生成，待独立复核选参、费用与分组结果 |
| T04 预测 / 图 F02 | [IC、ICIR 与正值月份](REVIEW.md) | [分年与排名复算](report/study/annual.csv)及[模型扩展](report/models/README.md)待复核 |
| T05 P1–P4 | [开发配对差](tables/paired.csv) | [修正后复算](report/study/primary.csv)，正式推断仅做合成数据单测 |
| T06 组合 / 图 F03 | [理想情景](tables/portfolios.csv)、[月度路径](tables/trades_base.csv) | P01、P03 复核账本和主动风险，P06 核实受限成交证据 |
| T07 费用与换手 / 图 F04、F05 | [毛差与净差](REVIEW.md) | [P04 换手分解与 P05 调仓惩罚](report/study/README.md)待复核 |
| T08 稳健性 / 图 F06 | [实验计划](../docs/PLAN.md) | [F02 全池暴露、F01 和 P02 子样本](report/study/README.md)，历史行业版本及日线代表性受限 |

## 分组工作交接

数据与模型通过证券代码和信号月连接，保留公告、信号、入场、退出、版本、训练截止日和有效股票数。组合模块从同版预测接收股票月得分，分别输出目标、成交、费用、现金、持仓、净值和缺失处理。统计按月配对，不把股票行数当时间样本量。

组员复核时写清主张、表图编号、运行号、代码版本、输入、筛选条件、样本与单位、复算步骤、差异、失败记录和解释边界。关键文献另按[阅读模板](../docs/REFERENCES.md)登记。与[小组作业要求](../docs/REQUIREMENTS.md)对齐，互评始终由个人单独提交。
