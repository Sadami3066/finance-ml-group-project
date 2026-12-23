# V1 报告证据包

版本 3918767，运行 baseline。阶段为历史验证，未撰写论文。现有汇总已归入 [evidence](evidence/)，逐股数据保留本机。独立组员复跑及署名待确认。

| 证据编号 | 可以写入讨论的事实 | 原始证据与复核方法 |
| --- | --- | --- |
| E01 | 教师面板与自采年报的文件版本 | [输入指纹](evidence/input_sha256.csv)，一份课堂面板及 90 页年报响应。明细在本机 data/raw |
| E02 | 三因子共同池为 82,228 条，可算 IC 的为 82,103 条 | [覆盖](evidence/coverage.csv)仅对 202001–202212 汇总 common 和 paired，差 125。roe、mom 不是顺序扣减 |
| E03 | 2020 首次拟合最晚信号为 201911，最晚退出 2020-01-02 | [年度拟合与参数](evidence/selection.json)、[全候选月表](evidence/candidate_rank_ic.csv) |
| E04 | Ridge 加入两因子月均排序差约 −0.0258，随机森林对三因子 Ridge 约 +0.0161 | [配对月差](evidence/paired_ic.csv) 的 both、nonlinear 均值，结合 [逐年结果](evidence/yearly_ic.csv) |
| E05 | 单 EP 月均 0.0292，随机森林 0.0195 | [月度 IC](evidence/monthly_ic.csv)、[汇总](evidence/metrics.csv)，仅按月等权，不能以逐月绝对值代替 |
| E06 | 正的排序相关不保证最高组收益最优，预测误差未优于历史均值 | [五组收益](evidence/quintiles.csv)、[逐月 MSE](evidence/monthly_mse.csv) |
| E07 | 中位数情景下普通森林与 EP 年化差从零费率 +0.137 个百分点到每侧 10 bp −0.497 个百分点 | [组合情景](evidence/ideal_summary.csv)筛选 median、standard，按相同费率对照 cagr。仅为解释性对照，非 P3 |
| E08 | 缓冲使森林月均双边换手由 74.75% 降至 48.00%，净收益变化很小 | 同表 10 bp 下 RF3 的两种 policy，连同 down30 和 up30 两种假设复算，不能称为实际成交 |
| E09 | 独立交易日历与行情抽查 | [核查记录](../../../docs/DATA_SOURCES.md)，96 个月，106 条有效价格对比，1 条超阈值，覆盖有限 |

## 文献与课程连接

- 06 为教师表正式发表的 RFS 论文，支持以交易成本和风险检验投资价值。本组比较得分与持仓规则，未复现原论文的权重学习。
- 01 按教师表列为工作论文，用于解释历史均值预测基准。不能把它标成已发表顶刊。
- 另外核对 Gu、Kelly、Xiu 的机器学习资产定价研究，以及 Novy-Marx、Velikov 的交易成本与持有阈值研究。书目与阅读待办见 [来源索引](../../../records/SOURCES.md)。

本包中数值须与 V1 说明一致。课堂数据授权、公告版本、缺失原因、组内独立核查与正式交易证据均未结案。
