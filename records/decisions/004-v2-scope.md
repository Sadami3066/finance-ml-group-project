# 004　研究问题、实验计划和已有结果分开管理

2026-12-23。用户要求结合原始提交、两份历史回复及后续研究判断重整仓库。此记录修正 003 对工作范围的过窄解释，保留 003 对主比较及历史探索的决定。

## 回查依据

| 提交 | 当时确定了什么 | 本版如何处理 |
| --- | --- | --- |
| [43c0a58](https://github.com/Sadami3066/finance-ml-group-project/blob/43c0a58/RESEARCH_PLAN.md) | 信息、模型、实施三层证据，P1–P4 主要比较，G0–G7 和 T01–T08、F01–F06 | 保留题目、对照方向、预先约定的稳健性和证据边界 |
| 3dbd5f9、3918767 | 三因子开发验证、费用模拟、离线复核 | V1 冻结，零费用与扣费后排序可能相反 |
| [baf202f](https://github.com/Sadami3066/finance-ml-group-project/blob/baf202f/docs/V2.md) | 同题增加因子、学习目标、风险与交易改进 | 继续作为 V2 工作范围 |
| 5e51d31、4f98a1e | 独立行情抽查与失败留档 | 记录覆盖范围和未匹配，不当成全量验证 |
| [c5e43ee](https://github.com/Sadami3066/finance-ml-group-project/blob/c5e43ee/docs/V2.md) | 十二节协议与 B0 至 T2 八组实验，双线交付 | 还原方法、优先级和依赖，后续任务制取代旧日期安排 |
| c660aab 至 451ecdc | 逐年选参以及另一路探索 | 保留向前验证方法，额外探索仅归档 |
| ccfd760 | 恢复 P1–P4 并核对 dev2main01 | 六张表是开发基线，不代表 V2 全部完成 |

## 新的执行依据

1. [总纲](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/RESEARCH_PLAN.md)限定研究问题。[正式协议](../../docs/EXPERIMENT_PROTOCOL.md)与原配置保留冻结程序，不能用扩展替换四项主要检验。早期计划中关于不做复杂求解的范围适用于当时的基础验收，后续的成本优化只作扩展。
2. [V2 计划](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/docs/V2.md)约定方法与预算提案，[任务表](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/research/README.md)管理实施状态。早期优先级 P0、P1、P2 统一显示为基础、深化、储备。与主检验 P1–P4、实验 M1、任务 M01、结果图 F01 分开，表图一律称“图 F01”等。
3. 保留投资者现实动机一句。撤下的主体画像、延迟择模和年度切换实验不恢复。资金容量仅属原计划中的交易实施储备。市场时期差异用于诊断泛化。
4. 恢复研究深度不等于启动所有候选。当前只重新组织材料并从既有公开表复算描述值。没有新增拟合、数据采集或正式检验。保持任务制、公开仓库边界、两条复核线和暂停展示的决定。
