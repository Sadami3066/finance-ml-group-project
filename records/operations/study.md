# 开发期实验复算 · 2026-12-27

[事前登记](../decisions/010-study.md) · [研究输出](../../output/report/study/README.md) · [文献卡](../SOURCES.md) · [运行指纹](study.json)

先按[模型扩展](models.md)复现同版修正面板、逐年网格和 eval01 得分。默认使用 .private/provenance 和 .private/models/eval01。按[操作记录](../README.md)为各步分配新编号，下面只列底层命令。日线下载依赖 BaoStock 0.9.4，缓存只存本地。教师数据声明沿用原项目，无需重复提交。

```bash
run=.private/recheck-study
mkdir -p "$run"
.venv/bin/python -m tools.study.full "$run/full"
ln -s "$(realpath .private/study/daily)" "$run/daily"
.venv/bin/python -m tools.study.daily "$run/diagnostics"
.venv/bin/python -m pytest -q tests/test_study.py
```

- study-deps 隔离试装优化依赖，最终直接按行业二分求解，复算不需要该安装。study-full 首次计算后，full2 补充独立秩相关、风险、年度差与持仓重合。full3 重跑 11 张公开表逐份一致。重放每期买卖额和期末资产，与原计算路径逐月对账。
- study-fetch 首轮连续超时后主动停止，保留已完成文件。fetch2 以三个独立连接继续固定名单，实际取得 45 只后登录失败。fetch3 单连接返回 10001011，已停止请求。原始命令为 PYTHONPATH=.private/gaps-deps .venv/bin/python tools/study/fetch.py .private/study/daily。当前只用已归档缓存复算，离开该环境需要获准使用同一快照。日期上限只供计算开发期末收益。每次重新获取可能遇到数据修订，应先对照本机 manifest。
- daily1 首次试算。daily2 固定原名单位置和摘要，后续即使多取到股票也不会改变这次的样本。7 张表逐份一致。tests 首次检查时运行索引尚未导出，链接测试失败，导出后 tests2 全部 54 项通过。正式统计模块仅用合成序列对照 HAC 矩阵、Holm 占位和日历完整性。
- 只发布两个运行目录 public 下的汇总。股票清单、逐笔输入、持仓、预测、请求内容、原始日志及正式材料均不在公开结果中。版本由本记录所在提交定位，运行时工作树含尚未提交的修改。
- 手算核对见 tests/test_study.py。1 元现金两只等权，每侧 0.001，建仓各买 0.5 / 1.001。分别涨跌 10% 后总资产为 1 / 1.001，卖出 0.05 / 1.001，扣卖费后再买入 0.05 × 0.999 / 1.001²，前后资产差等于买卖额之和的 0.001 倍。十只股票按 A 到 J 排列，持有 B 和 C 时，普通选 A、B，缓冲保留 B、C。
