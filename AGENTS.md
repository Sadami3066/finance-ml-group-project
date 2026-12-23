# 本项目协作规则

- 保留已提交的研究题目。先看 RESEARCH_PLAN.md、docs/REQUIREMENTS.md、docs/V2.md 和 records/README.md。不得把个人作业的评分表或虚拟盘写成小组要求。
- 先读 records/decisions/004-v2-scope.md 和 research/README.md。P1–P4 是四项主检验。V2 同时保留 B0、B1、F1、F2、M1、M2、T1、T2 八组实验，基础核验、深化和条件储备分开。dev2main01 仅是开发基线。严禁把归档的投资者择模探索恢复为任务。
- 当前状态以 research/tasks.json 为准。改动后执行 python3 research/registry.py --write 并同步检查文档与证据。新增实验登记参照 research/EXPERIMENT.md，候选计划不等于已运行，只有可核实的证据才更新状态。
- V2 已启动开发期实验。只用截至 202212 的信号月。正式测试继续封存。计划按任务与依赖推进，不按天排期。暂停展示人员安排、PPT 和论文定稿。
- 每次实质操作要能追踪。命令型操作用 tools/record.py，保留输入、输出、环境、代码、命令和失败原因。文档编辑、人工判断、来源核查及 AI 协作另记入 records/，配合 Git 差异。关键会话原件另存脱敏备份，不伪造缺失的历史。
- 每次版本迭代都准备 output/presentation/vN 与 output/report/vN 两份复核材料。版本目录内不写正式 PPT 或论文。实际演示稿和正式报告仅在各自 final 目录制作。
- 不共享互评。逐股数据、完整日志、原始附件、个人资料、定稿和提交包留在受控目录。Pages 是公开站点，禁止把内部记录、原始文件或全部仓库发布。
- 核对变更前后的 V1 指纹，同时运行 tools/check_delivery.py。变更展示站点时本地构建预览，检查目录、筛选、图表与手机视图。
