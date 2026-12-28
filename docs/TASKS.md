# 研究任务

先读[研究总纲](README.md)和[详细实验设计](PLAN.md)。点击编号查看看板。公开 Issue 记录认领，复核证据按[模板](../records/reviews/README.md)提交。任务依赖表示产物交接顺序，不按天排期。

可认领表示前置任务已满足，实际负责人以同号 Issue 为准。待复核表示已有材料，仍需另一人检查。按基础、深化、储备分组。实验编号对应研究计划，任务编号用于认领。

修改 [tasks.json](tasks.json) 后执行 `python3 tools/tasks.py --write`。本页和工作台共用这一份记录。

## 基础

| 任务 | 实验 | 进度 | 输入与验收 |
| --- | --- | --- | --- |
| [D05](https://sadami3066.github.io/finance-ml-group-project/#tasks/D05) 共同池与缺失核对 | B0 | 待复核 · [依据](../records/reviews/D05/README.md) | monthly_ic、trades_base。交逐月样本表，核对 82,228 行、125 个缺口和目标持仓数。汇总只能查数量，身份核对另查本地键。 |
| [M05](https://sadami3066.github.io/finance-ml-group-project/#tasks/M05) 独立复算信息与模型增量 | B1 | 待复核 · [依据](../output/report/study/README.md) | monthly_ic、paired。交 P1、P2 逐月差、分年均值、胜出月份和去掉最佳月的变化，保留负结果。 |
| [P03](https://sadami3066.github.io/finance-ml-group-project/#tasks/P03) 独立复算净收益与换手 | T1 | 待复核 · [依据](../output/report/study/README.md) | trades_base、portfolios。交 P3、P4 月差、换手、毛净年化和费率对照，核对缺失假设是否改变方向。 |
| [D06](https://sadami3066.github.io/finance-ml-group-project/#tasks/D06) 确认课堂数据用途与独立替代 | 来源 | 已完成 · [依据](../docs/DATA_SOURCES.md) | 课程数据包指纹与组内确认的提交规则。区分小组使用、统一提供和再分发三种许可。交授权依据或未确认清单，明确独立重建路径。 |
| [D01](https://sadami3066.github.io/finance-ml-group-project/#tasks/D01) 核查原始年报与修订 | 来源 | 待复核 · [依据](../output/report/provenance/README.md) | 公告原件、报告期和更新时间。交原披露、更正、迟报各一条时间线，标出无法还原的数值及受影响比例。 |
| [D02](https://sadami3066.github.io/finance-ml-group-project/#tasks/D02) 追踪 125 条持有期收益缺口 | 来源 | 待复核 · [依据](../output/report/gaps/README.md) | D05 缺失清单、交易日状态、停复牌与变更公告。复核 29 条买入端与 96 条卖出端停牌，核对代码变更、持仓权重、跨月冻结及期末未结算头寸。退市、清算与其他未知项单列。 |
| [D03](https://sadami3066.github.io/finance-ml-group-project/#tasks/D03) 独立重建日行情与月度标签 | 来源 | 进行中 · [依据](../output/report/provenance/README.md) | 历史名单与日历，30 只分层样本和 55 个超差持有期。待补全市场覆盖与复权来源。按数据来源方案先分层核对 30 只，交未匹配数、异常回查和全量覆盖清单。抽样不能替代全量日面板。 |
| [M01](https://sadami3066.github.io/finance-ml-group-project/#tasks/M01) 逐股复核初次验证 | B0 | 待复核 · [依据](../docs/PILOT.md) | 初次验证指纹及有权限的本地明细。独立核对股票月键、六组得分、并列名次和每月有效对数。 |
| [M02](https://sadami3066.github.io/finance-ml-group-project/#tasks/M02) 复核向前选参与过拟合 | B1 | 待复核 · [依据](../output/report/models/README.md) | folds、candidate_ic、monthly_ic。重选三年参数，列出最后标签终点，比较训练、内层和外层表现，说明不同年份变化。 |
| [P01](https://sadami3066.github.io/finance-ml-group-project/#tasks/P01) 核对交易账本与现金守恒 | T1 | 待复核 · [依据](../output/tables/trades_base.csv) | 交易明细、费用和持仓规则。手算建仓、权重漂移、先卖后买和缓冲保留各一例，列出交易前后资产差。 |
| [S02](https://sadami3066.github.io/finance-ml-group-project/#tasks/S02) 补齐文献阅读与方法对照 | 文献 | 进行中 · [依据](../records/SOURCES.md) | 文献索引及论文方法章节。交阅读卡，逐项记录基准、样本、成本、采用部分和差异。区分工作论文和正式发表研究。 |
| [S03](https://sadami3066.github.io/finance-ml-group-project/#tasks/S03) 把排名、持仓、市值加权和 Alpha 对齐 | 诊断 | 待复核 · [依据](../output/report/forward/diagnostics/README.md) | 开发期与留出期主表、016 事后金融诊断。核对 EW 与 VW 净年化、面板内三因子 Alpha、R2_oos、五组单调性、IC 衰减及 2021/2024 冲击切片。保留可交易性缺口。 |
| [S01](https://sadami3066.github.io/finance-ml-group-project/#tasks/S01) 核对证据并冻结正式方案 | 冻结 | 受阻 · 等待 D01、D02、D03、D05、M01、M02、M05、P01、P03、S02、S03 · [依据](../docs/PREFLIGHT.md) | 所有主比较的风险、数据与复核结论。列出纳入与放弃的扩展，记录数据和代码指纹、证据等级及可报告范围。证据不足走书面缩限，绝不自动打开测试。 |
| [S00](https://sadami3066.github.io/finance-ml-group-project/#tasks/S00) 保存初次验证证据 | B0 | 已完成 · [依据](../records/HISTORY.md) | 3918767 及 12 个结果指纹。归档完成仅指历史文件完整，独立复算另见 M01。 |

## 深化

| 任务 | 实验 | 进度 | 输入与验收 |
| --- | --- | --- | --- |
| [F01](https://sadami3066.github.io/finance-ml-group-project/#tasks/F01) 比较三因子与七因子扩展（外部日线已归档） | F1 | 待复核 · 等待 D03、D05 · [依据](../output/report/forward/README.md) | 课堂面板衍生七因子及开发期对称中性化对照。核对三因子与七因子同池增量及滞后反转代理口径；015 外部日线十一因子因换源与流动性冲突按 016 归档留存。 |
| [F02](https://sadami3066.github.io/finance-ml-group-project/#tasks/F02) 检查行业、规模、市值加权与三因子 Alpha | F2 | 待复核 · 等待 D05 · [依据](../output/report/forward/diagnostics/README.md) | 历史行业、总市值、三因子与七因子主得分。核对 RF3/R3 与七因子模型的四类风格控制、EW 与 VW 对照、面板内三因子 Alpha 及开发期对称中性化敏感性。 |
| [M06](https://sadami3066.github.io/finance-ml-group-project/#tasks/M06) 加入 LightGBM 回归 | M1 | 待复核 · 等待 M02、D05 · [依据](../output/report/models/README.md) | 共同三因子、相同时间折与已登记参数。先和 Ridge、森林比较。交六组候选的全表、逐月预测、拟合差距、排序与高分组收益。 |
| [M03](https://sadami3066.github.io/finance-ml-group-project/#tasks/M03) 比较回归与 LambdaMART 排序（负面案例归档） | M2 | 待复核 · 等待 M06 · [依据](../output/report/models/README.md) | 同一提升树框架和月份分组。只改学习目标。已查明 truncation=30 截断错配致后 20% 尾部亏损扩大，按 016 降级为负面方法案例，不列主表。 |
| [P04](https://sadami3066.github.io/finance-ml-group-project/#tasks/P04) 分解缓冲的收益和费用 | T1 | 待复核 · 等待 P01、P03 · [依据](../output/report/study/README.md) | 普通与缓冲的同源预测及交易路径。比较相邻月排名、前 20% 留存、买卖额、费用和毛净差。分清持仓变化与费用拖累。 |
| [P05](https://sadami3066.github.io/finance-ml-group-project/#tasks/P05) 比较有无成本惩罚的组合 | T2 | 待复核 · 等待 P01、F02 · [依据](../output/report/study/README.md) | 校准收益、风险与上期真实模拟持仓。固定仓位、风险预算和成本，加入调仓惩罚。交样本外净表现、换手、暴露与不可行记录。 |
| [P02](https://sadami3066.github.io/finance-ml-group-project/#tasks/P02) 区分决策频率与执行频率 | T2 | 进行中 · 等待 D03、D02、P01 · [依据](../output/report/diagnosis/README.md) | 日行情、结算证据与交易规则。先固定月信号比较执行安排，再固定 20 日预测期比较月、周、日决策。交重叠标签剔除和共同月历结果。 |

## 储备

| 任务 | 实验 | 进度 | 输入与验收 |
| --- | --- | --- | --- |
| [P06](https://sadami3066.github.io/finance-ml-group-project/#tasks/P06) 还原受限成交与退出 | 实施 | 受阻 · 等待 D02、D03、P01 · [依据](../output/report/diagnosis/README.md) | 缺方向性成交、公司行动和清算证据。复核涨跌停、停复牌、退市及换股。受阻买入留现金、卖出留旧仓。缺结算不宣称可交易收益。 |
| [P07](https://sadami3066.github.io/finance-ml-group-project/#tasks/P07) 评估冲击和容量敏感性 | 实施 | 受阻 · 等待 P06 | 缺成交量、冲击参数和实施证据。按参与率重放交易，报告假设、约束和失效范围，不能由固定比例费用推算真实容量。 |
| [M07](https://sadami3066.github.io/finance-ml-group-project/#tasks/M07) 深度与序列模型的可行性 | 模型 | 受阻 · 等待 M06 | 缺足够序列、独立预算与新增信息依据。先交必要性说明、序列覆盖和试验预算，保留不开展的决定。未登记不得训练。 |
