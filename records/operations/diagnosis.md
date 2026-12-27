# 开发期诊断与预审 · 2026-12-27

[登记](../decisions/012-diagnosis.md) · [五项实验的运行摘要](diagnosis.json) · [结果](../../output/report/diagnosis/README.md) · [预审](../../docs/PREFLIGHT.md)

起点 c2316ae。每项运行两次，第二次用排版后的最终脚本，12 张汇总表逐字节对照。开发环境和输入按[模型扩展](models.md)和[日线归档](study.md)复原。需原版私有缓存，不能从公开汇总恢复逐股信息。新增运行使用新名称，逐步按[操作记录](../README.md)记录。完整日志位于本机 .private/operations/diagnosis-*。

| 模块 | 核对内容 | 失败时 |
| --- | --- | --- |
| check_fit | 月份等权、标签到期、逐年重选、六组得分 | 检查输入键和依赖版本，误差超 1e-10 停止 |
| shift | 固定模型、同参数重训、年度选参和 12 个验证候选 | 核对首年预测与全月候选 |
| exposure | 七组普通组合重排，行业和规模的两种顺序，尾部占比与损失 | 核对原路径、同时处理路径和加总恒等式 |
| settle | 用当期开盘估值单位重置持仓，先还原旧停牌表，再用实际持仓 | 被冻股份保留，当前价格未知的实际仓位拒绝估值 |
| daily | 归档开盘日重合检查，45 只与并集执行安排 | 缺价格不补，冲突或快照变化停止 |

底层命令示例。在项目根目录执行。只跑公开部分时跳过五个依赖私有数据的模块。

```bash
.venv/bin/python -m tools.diagnosis.snapshot
.venv/bin/python -m pytest -q
.venv/bin/python -m tools.diagnosis.snapshot --local
run=.private/diagnosis-recheck
mkdir "$run"
for part in shift exposure settle daily check_fit
do
  .venv/bin/python -m tools.diagnosis."$part" "$run/$part" || exit 1
  for file in "$run/$part"/*.csv
  do
    cmp "$file" "output/report/diagnosis/${file##*/}" || exit 1
  done
done
```

### 合成案例与真实证据的分界

- 一元建仓、零价格变动仍为一元，价格涨 10% 为 1.1。1.001 元以每侧 10 bp 建仓，实际买一元，末端无清仓费。两股从 0.6 和 0.4 恢复等权，成交合计 0.2。
- 旧仓 0.8 被冻，新股只能买 0.2。两只等权目标有一只买不到，留现金 0.5。下一期买不到的股票不能以旧仓身份保留。并列、保留超额、常数得分和失去资格单测见 tests/test_diagnosis.py。
- 合成停牌权益示例中 10 股每股 10 元，每股分红 1 元同时一拆二，调整后 20 股每股 4.5 元，应收 10 元。到账前不可买，到账后应收清零。未知比例或未知持仓终值停止。没有据此推断真实分红、换股及清算完成。
- 配对缺月、方差为零和 Holm 占位见 tests/test_inference.py。快照只核对内容变化，无正式执行入口。新模块未覆盖原始市场事件流，仍需独立验收。

[最终测试记录](diagnosis-tests.json)包含 63 项单元和汇总核对，全部通过。
