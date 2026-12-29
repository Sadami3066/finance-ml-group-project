# 历史提交与旧证据

[当前基线](../output/README.md)使用逐年选参。版本由 Git 保存，公开结果只在 `output/tables/` 维护。历史文档中的路径、进度、排期和临时方案只代表当时的情况。

| 需要查什么 | 固定入口 |
| --- | --- |
| 最初题目、四项检验、数据合同 | [43c0a58 总纲](https://github.com/Sadami3066/finance-ml-group-project/blob/43c0a58/RESEARCH_PLAN.md) · [早期数据调查](../tools/probes/README.md) |
| 整段选参，历史称 V1 | [3918767 原始实现与结果](https://github.com/Sadami3066/finance-ml-group-project/tree/3918767) · [十一份汇总和 E01–E09](https://github.com/Sadami3066/finance-ml-group-project/tree/c788cdd4bc89cf92df7720eaccf5518111dcbc98/output/report/v1) · [十二项指纹](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/records/v1_snapshot.json) · [离线报告](archive/validation.html) |
| 历史称 V2 的方法提案 | [早期方案](https://github.com/Sadami3066/finance-ml-group-project/tree/c788cdd4bc89cf92df7720eaccf5518111dcbc98/docs/archive) · [完整协议](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/docs/V2.md) · [旧目录建议](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/docs/EXECUTION_CHECKLIST.md) |
| 已撤回的条件分组与年度择模 | [当时代码](https://github.com/Sadami3066/finance-ml-group-project/tree/451ecdc) · [完整汇总和说明](https://github.com/Sadami3066/finance-ml-group-project/tree/c788cdd4bc89cf92df7720eaccf5518111dcbc98/output/report/v2/archive) · [撤回决定](decisions/003-primary-scope.md) |
| 逐年选参，现行开发基线 | [ccfd760 恢复原题](https://github.com/Sadami3066/finance-ml-group-project/commit/ccfd760) · [六张原表](https://github.com/Sadami3066/finance-ml-group-project/tree/c788cdd4bc89cf92df7720eaccf5518111dcbc98/output/report/v2/runs/dev2main01) · [范围核对](decisions/004-v2-scope.md) |
| 015 留出期冻结与 016 收口诊断 | [015 冻结登记](decisions/015-forward.md) · [016 收口与事后诊断](decisions/016-refocus.md) · [016 复算记录](operations/refocus.md) · [11 因子归档汇总](../output/report/forward/holdout/extra_summary.csv) |
| 017–018 事后稳健性复核与结论审计 | [017 稳健性复核](decisions/017-robustness.md) · [017 复算](operations/robustness.md) · [018 结论审计](decisions/018-conclusion-audit.md) · [018 复算](operations/conclusion-audit.md) · [018 报告](../output/report/forward/robustness/README.md) |
| 019 Windows 可移植性与材料补强 | [019 可移植性决定](decisions/019-portability.md) · [排序汇总工具](../tools/report_ranking.py) · [留出期排序统计](../output/report/forward/holdout/ranking_stats.csv) |
| 展示、报告与研究回顾 | [整理前完整仓库](https://github.com/Sadami3066/finance-ml-group-project/tree/c788cdd4bc89cf92df7720eaccf5518111dcbc98) · [历史展示计划](https://github.com/Sadami3066/finance-ml-group-project/tree/c788cdd4bc89cf92df7720eaccf5518111dcbc98/output/presentation) · [历史报告结构](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/output/report/v2/PLAN.md) |

首次试跑 dev01 暴露森林只抽一行及候选列索引错误，未产生有效结果。修复后 dev02、dev03 的逐股得分与核心汇总一致。baseline 增加缺失明细和校验。后来 dev2main01 只复用了 dev2fit01/base 的共同池预测，未纳入其它条件。模型和结果由 AI 辅助实现及复算，独立人工复核仍待完成。

## 在本地查旧材料

完整克隆中运行以下命令。第二条将整理前的材料解压到新的临时目录，不改变当前分支。历史公开文件不含原始数据。

```bash
git log --oneline --all
dest=$(mktemp -d) && git archive c788cdd | tar -x -C "$dest"
echo "$dest"
python3 tools/check.py --history
```

浅克隆可直接使用上表的固定链接。运行原脚本应在对应提交的独立目录中按该版说明准备数据，不能拿历史结果冒充新实验。
