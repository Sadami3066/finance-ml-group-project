# 恢复原定四项比较 · 2026-12-23

用户明确保留原题和研究主线。对照原方案、c5e43ee 的总纲、课程验收表及研究配置。范围决定见 [003](../decisions/003-primary-scope.md)。旧记录仍是历史事实，不再指导当前实验。

| 步骤 | 复核内容 |
| --- | --- |
| scope-pre | 修改前检查 V1 的 12 个文件指纹、双线目录和链接 |
| 主线整理 | 从默认拟合和评价中撤下附加情景与选择规则，保留原共同池的六组得分和年度向前选参。dev2eval01、dev2post01 移至 [历史归档](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/output/report/v2/archive/README.md)。旧脚本和完整环境可从 451ecdc 回查 |
| scope-replay | 用既有 dev2fit01/base 的预测执行 `.venv/bin/python -m Code.dev2_eval dev2fit01 dev2main01`。没有重新拟合，没有新增测试期结果 |
| scope-compare、scope-publish-tables | 旧表按 scenario 等于 base 筛选，paired 再限 P1–P4。按新表同名列逐行精确比较，六表一致。只复制汇总至 [当前结果](https://github.com/Sadami3066/finance-ml-group-project/tree/c788cdd4bc89cf92df7720eaccf5518111dcbc98/output/report/v2/runs/dev2main01) |
| 文档与协作 | 更新总纲、方法、解读、报告入口、看板和复核模板。原探索仅作记录。展示与定稿暂停 |
| scope-site、scope-browser | 只加载主线汇总。桌面和手机宽度核对 P1–P4 数值、排序曲线、费用切换、任务筛选、文档和 V1 报告 |
| scope-test、scope-check | 合成和回归测试通过。重算四项差值、三个年度的参数、135 条组合汇总的结构及 9 条主要净值路径 |
| scope-v1、scope-v1-final | 首次检查时本日志尚未生成，链接检查失败。补齐日志后重新检查 |

操作索引见同目录 scope.json。运行命令、环境及部署记录由本机记录工具保存。以上均为自动核验和 AI 辅助检查，组员独立复核待认领。
